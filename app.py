from flask import Flask, render_template, request, redirect
from models import db, Brand, Persona, Opportunity, DiscoveryConfig, Prompt, ActivePersona
from services.discovery_engine import simulate_discovery
from seed import seed_personas
from reddit_mock import fetch_posts
from ai_mock import generate_reply
from models import PostDraft

app = Flask(__name__)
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

    posts = fetch_posts()

    active = ActivePersona.query.first()
    persona_obj = Persona.query.get(active.persona_id) if active else Persona.query.first()

    from random import randint

    for p in posts:

        brand = Brand.query.first()
        reply_prompt = get_active_prompt("reply")

        # fallback if no prompt active
        reply_tpl = reply_prompt.content if reply_prompt else "Reply as {persona}: {post}"

        reply_input = render_template_string(
            reply_tpl,
            post=p['content'],
            persona=persona_obj.name,
            brand=(brand.name if brand else "your brand")
        )

        # mock AI generator uses the final composed input
        reply = generate_reply(reply_input, persona_obj.name)

        opp = Opportunity(
            title=p['title'],
            content=p['content'],
            subreddit=p.get('subreddit','startups'),
            author=p.get('author','reddit_user'),
            permalink=p.get('permalink','#'),
            created_utc=p.get('created_utc','1h ago'),

            ai_score=randint(50,95),
            relevance=randint(50,95),
            intent=randint(50,95),
            urgency=randint(50,95),

            ai_reply=reply,
            persona_used=persona_obj.name,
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

@app.route('/persona', methods=['GET','POST'])
def persona():
    if request.method == 'POST':
        if 'select' in request.form:
            from ai_mock import generate_reply
            ActivePersona.query.delete()

            a = ActivePersona(persona_id=request.form['select'])
            db.session.add(a)
            db.session.commit()

            persona_obj = Persona.query.get(request.form['select'])

            # 🔁 REGENERATE REPLIES FOR ALL NEW LEADS
            opps = Opportunity.query.filter_by(status='new').all()

            for o in opps:
                brand = Brand.query.first()
                reply_prompt = get_active_prompt("reply")
                reply_tpl = reply_prompt.content if reply_prompt else "Reply as {persona}: {post}"

                reply_input = render_template_string(
                    reply_tpl,
                    post=o.content,
                    persona=persona_obj.name,
                    brand=(brand.name if brand else "your brand")
                )

                o.ai_reply = generate_reply(reply_input, persona_obj.name)
                o.persona_used = persona_obj.name

            db.session.commit()
        else:
            p = Persona(
                name=request.form['name'],
                tone=request.form['tone'],
                expertise=request.form['exp'],
                writing=request.form['write']
            )
            db.session.add(p)
            db.session.commit()
    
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