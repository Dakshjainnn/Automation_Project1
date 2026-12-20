from flask import Flask, render_template, request, redirect
from models import db, Brand, Persona, Opportunity, DiscoveryConfig, Prompt, ActivePersona
from services.discovery_engine import simulate_discovery
from seed import seed_personas
from reddit_mock import fetch_posts
from services.gemini_service import gemini_score_and_reply
from models import PostDraft

def get_active_persona_obj():
    active = ActivePersona.query.first()
    return Persona.query.get(active.persona_id) if active else Persona.query.first()

def get_active_prompt(prompt_type: str):
    # prompt_type: "analysis" or "reply"
    return Prompt.query.filter_by(type=prompt_type, active=True).first()

def brand_to_text(b):
    if not b:
        return "No brand configured."
    return f"""Brand: {b.name}
Industry: {b.industry}
Audience: {b.audience}
Features: {b.features}
Pain points: {b.pain_points}
Description: {b.description}
"""

def persona_to_text(p):
    if not p:
        return "No persona configured."
    return f"""Persona: {p.name}
Tone: {p.tone}
Expertise: {p.expertise}
Writing sample: {p.writing}
"""

app = Flask(__name__)
@app.route("/gemini-models")
def gemini_models():
    import os
    from google import genai

    key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not key:
        return {"error": "GEMINI_API_KEY not set"}, 400

    client = genai.Client(api_key=key)

    out = []
    for m in client.models.list():
        # keep it simple: just show name + supported methods if available
        out.append({
            "name": getattr(m, "name", None),
            "supported_generation_methods": getattr(m, "supported_generation_methods", None),
        })

    return {"count": len(out), "models": out}
app.config['SQLALCHEMY_DATABASE_URI']='sqlite:///data.db'
db.init_app(app)

# Flask 3.x fix: initialize DB + seed at startup using app_context
with app.app_context():
    db.create_all()
    seed_personas()
    
def get_active_persona():
    active = ActivePersona.query.first()
    return Persona.query.get(active.persona_id) if active else Persona.query.first()

def get_active_prompt(ptype: str):
    return Prompt.query.filter_by(type=ptype, active=True).first()

def render_template_string(tpl: str, **vars):
    # simple variable replacement: {post}, {persona}, {brand}
    out = tpl
    for k, v in vars.items():
        out = out.replace("{" + k + "}", str(v))
    return out
@app.route('/')
def home():
    return redirect('/dashboard')

@app.route('/discover')
def discover():
    from services.gemini_service import gemini_score_and_reply

    from services.reddit_service import fetch_posts_real

    cfg = DiscoveryConfig.query.first()
    subs = [s.strip() for s in (cfg.subreddits or "").split(",")] if cfg else ["startups"]
    keys = [k.strip() for k in (cfg.keywords or "").split(",")] if cfg else []

    posts = fetch_posts_real(subreddits=subs, keywords=keys, limit=5)

    persona_obj = get_active_persona_obj()
    brand = Brand.query.first()

    analysis_prompt = get_active_prompt("analysis")
    reply_prompt = get_active_prompt("reply")

    analysis_template = analysis_prompt.content if analysis_prompt else "Analyze this post: {post}\nBrand info: {brand}"
    reply_template = reply_prompt.content if reply_prompt else "Write a helpful reply to: {post}\nPersona: {persona}"

    for p in posts:
        post_text = p.get("content", "")
        title = p.get("title", "")

        result = gemini_score_and_reply(
            post_text=post_text,
            brand_text=brand_to_text(brand),
            persona_text=persona_to_text(persona_obj),
            analysis_prompt_template=analysis_template,
            reply_prompt_template=reply_template,
            model="models/gemini-2.0-flash"
        )
        print("AI RESULT:", result)

        opp = Opportunity(
            title=title,
            content=post_text,
            subreddit=p.get('subreddit', 'startups'),
            author=p.get('author', 'reddit_user'),
            permalink=p.get('permalink', '#'),
            created_utc=p.get('created_utc', 'recent'),

            ai_score=result["ai_score"],
            relevance=result["relevance"],
            intent=result["intent"],
            urgency=result["urgency"],

            ai_reply=result["reply"],
            persona_used=persona_obj.name if persona_obj else "Unknown",
            status="new"
        )

        db.session.add(opp)

    db.session.commit()
    return redirect('/dashboard')

@app.route('/activate-discovery')
def activate_discovery():

    from flask import current_app

    with current_app.app_context():
        simulate_discovery()

    return redirect('/dashboard')

@app.route('/status/<id>/<s>')
def move(id,s):
    o = Opportunity.query.get(id)
    o.status = s
    db.session.commit()
    return redirect('/')

@app.route('/persona', methods=['GET', 'POST'])
def persona():
    if request.method == 'POST':

        # ✅ 1) Switch Active Persona
        if 'select' in request.form:
            from services.gemini_service import gemini_score_and_reply

            selected_id = request.form.get('select')
            if not selected_id:
                return "Missing persona id", 400

            # Set active persona (keep only one row)
            ActivePersona.query.delete()
            active_row = ActivePersona(persona_id=int(selected_id))
            db.session.add(active_row)
            db.session.commit()

            # Load selected persona object
            persona_obj = Persona.query.get(int(selected_id))
            if not persona_obj:
                return "Persona not found", 404

            # ✅ Get brand + active prompts
            brand = Brand.query.first()
            analysis_prompt = get_active_prompt("analysis")
            reply_prompt = get_active_prompt("reply")

            analysis_template = (
                analysis_prompt.content
                if analysis_prompt
                else "Analyze this post: {post}\nBrand info: {brand}"
            )

            reply_template = (
                reply_prompt.content
                if reply_prompt
                else "Write a helpful reply to: {post}\nPersona: {persona}"
            )

            # ✅ 2) Regenerate replies for all NEW leads using Gemini
            opps = Opportunity.query.filter_by(status='new').all()

            for o in opps:
                result = gemini_score_and_reply(
                    post_text=o.content,
                    brand_text=brand_to_text(brand),
                    persona_text=persona_to_text(persona_obj),
                    analysis_prompt_template=analysis_template,
                    reply_prompt_template=reply_template,
                    model="models/gemini-2.0-flash"
                )

                # Update reply + persona used (and scores for evaluation)
                o.ai_reply = result.get("reply", o.ai_reply)
                o.persona_used = persona_obj.name

                o.ai_score = result.get("ai_score", o.ai_score)
                o.relevance = result.get("relevance", o.relevance)
                o.intent = result.get("intent", o.intent)
                o.urgency = result.get("urgency", o.urgency)

            db.session.commit()

        # ✅ 3) Create new persona
        else:
            p = Persona(
                name=request.form.get('name'),
                tone=request.form.get('tone'),
                expertise=request.form.get('exp'),
                writing=request.form.get('write')
            )
            db.session.add(p)
            db.session.commit()

    # Render UI
    active = ActivePersona.query.first()
    return render_template(
        'persona.html',
        data=Persona.query.all(),
        active=active.persona_id if active else None
    )

@app.route('/brand', methods=['GET','POST'])
def brand():

    b = Brand.query.first()

    if request.method == 'POST':
        if not b:
            b = Brand()

        b.website = request.form['website']
        b.name = request.form['name']
        b.industry = request.form['industry']
        b.audience = request.form['audience']
        b.features = request.form['features']
        b.pain_points = request.form['pain']
        b.description = request.form['desc']

        db.session.add(b)
        db.session.commit()

    return render_template('brand.html', data=b)

@app.route('/discovery', methods=['GET', 'POST'])
def discovery_setup():

    d = DiscoveryConfig.query.first()

    if request.method == 'POST':

        if not d:
            d = DiscoveryConfig()

        d.subreddits = request.form.get('subs', '')
        d.keywords = request.form.get('keys', '')
        d.competitors = request.form.get('comp', '')
        d.priority = request.form.get('priority', 'Low')
        d.scope = request.form.get('scope', 'global')
        d.active = True if 'active' in request.form else False

        db.session.add(d)
        db.session.commit()

    # Refresh from DB after commit
    d = DiscoveryConfig.query.first()

    summary = {
        "subs": len([s for s in d.subreddits.split(',') if s.strip()]) if d and d.subreddits else 0,
        "keys": len([k for k in d.keywords.split(',') if k.strip()]) if d and d.keywords else 0,
        "high": 1 if d and d.priority == "High" else 0,
        "rate": "Active" if d and d.active else "Inactive"
    }

    return render_template('discovery.html', data=d, summary=summary)

@app.route('/prompts', methods=['GET','POST'])
def prompts():

    if request.method == 'POST':

        if 'activate' in request.form:

            p = Prompt.query.get(request.form['activate'])

            # deactivate all prompts of same type
            Prompt.query.filter_by(type=p.type).update({'active':False})

            p.active = True
            db.session.commit()

        else:
            p = Prompt(
                name=request.form['name'],
                type=request.form['ptype'],
                content=request.form['content']
            )
            db.session.add(p)
            db.session.commit()

    data = Prompt.query.all()

    def validate(p):
        if p.type == 'analysis':
            return '{post}' in p.content and '{brand}' in p.content
        if p.type == 'reply':
            return '{post}' in p.content and '{persona}' in p.content
        return False

    return render_template('prompts.html', data=data, validate=validate)

@app.route("/activate_prompt", methods=["POST"])
def activate_prompt():
    pid = request.form.get("id")
    if not pid:
        return "Missing prompt id", 400

    p = Prompt.query.get(int(pid))
    if not p:
        return "Prompt not found", 404

    # deactivate all prompts of same type
    Prompt.query.filter_by(type=p.type).update({"active": False})
    p.active = True
    db.session.commit()

    return redirect("/prompts")

@app.route('/mock_opps')
def mock_opps():

    from random import randint

    for i in range(5):

        o = Opportunity(
            title=f"Need help with marketing automation tool {i}",
            content="Looking for a solution that helps automate customer discovery",
            subreddit="startups",
            author="user123",
            permalink="https://reddit.com/test",
            created_utc="2h ago",

            ai_score=randint(40,95),
            relevance=randint(40,95),
            intent=randint(40,95),
            urgency=randint(40,95),

            ai_reply="Hey! This sounds exactly like something our platform helps with...",
            persona_used="Founder Persona",

            status="new"   # 🚨 THIS LINE WAS MISSING
        )

        db.session.add(o)

    db.session.commit()

    return "Mock Opportunities Added"

@app.route('/dashboard', endpoint='opportunity_dashboard')
def dashboard():

    new = Opportunity.query.filter_by(status='new').all()
    viewed = Opportunity.query.filter_by(status='viewed').all()
    replied = Opportunity.query.filter_by(status='replied').all()
    ignored = Opportunity.query.filter_by(status='ignored').all()

    return render_template(
        'dashboard.html',
        new=new,
        viewed=viewed,
        replied=replied,
        ignored=ignored
    )

@app.route('/mark/<int:id>/<status>')
def mark(id,status):
    o = Opportunity.query.get(id)
    o.status = status
    db.session.commit()
    return redirect('/dashboard')

@app.route('/update_reply/<int:id>', methods=['POST'])
def update_reply(id):
    o = Opportunity.query.get(id)
    if not o:
        return "Not found", 404

    o.ai_reply = request.form.get('ai_reply', o.ai_reply)
    db.session.commit()
    return redirect('/dashboard')

@app.route('/post-generator', methods=['GET'])
def post_generator():
    config = DiscoveryConfig.query.first()
    subreddits = []

    if config and config.subreddits:
        subreddits = [s.strip() for s in config.subreddits.split(',')]

    drafts = PostDraft.query.order_by(PostDraft.created_at.desc()).all()

    return render_template(
        'post_generator.html',
        subreddits=subreddits,
        drafts=drafts
    )

@app.route('/generate-post', methods=['POST'])
def generate_post():

    subreddit = request.form['subreddit']
    brand = Brand.query.first()
    persona = get_active_persona()

    # Simple mock generator logic
    title = f"How to solve {brand.industry if brand else 'this problem'} efficiently?"
    content = f"""
Hey r/{subreddit},

I'm {persona.name if persona else 'a founder'} working in {brand.industry if brand else 'SaaS'}.

We noticed many people struggle with:
{brand.pain_points if brand else 'manual processes and inefficiency'}.

Would love to hear how others are solving this.

Thanks!
"""

    draft = PostDraft(
        subreddit=subreddit,
        title=title,
        content=content.strip()
    )

    db.session.add(draft)
    db.session.commit()

    return redirect('/post-generator')

@app.route('/update-post/<int:id>', methods=['POST'])
def update_post(id):

    draft = PostDraft.query.get(id)
    if not draft:
        return "Not found", 404

    draft.title = request.form['title']
    draft.content = request.form['content']
    db.session.commit()

    return redirect('/post-generator')

if __name__ == '__main__':
    app.run(debug=True)