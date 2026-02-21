from flask_sqlalchemy import SQLAlchemy

from datetime import datetime

db = SQLAlchemy()

class Brand(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    website = db.Column(db.String(200))
    name = db.Column(db.String(100))
    industry = db.Column(db.String(100))
    audience = db.Column(db.String(200))
    features = db.Column(db.Text)
    pain_points = db.Column(db.Text)
    description = db.Column(db.Text)
    last_analyzed = db.Column(db.DateTime, default=datetime.utcnow)

class Persona(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    tone = db.Column(db.String(200))
    expertise = db.Column(db.String(200))
    writing = db.Column(db.Text)


class Opportunity(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.Text)
    content = db.Column(db.Text)

    subreddit = db.Column(db.String(120))
    author = db.Column(db.String(120))
    permalink = db.Column(db.Text)
    created_utc = db.Column(db.Integer)

    ai_score = db.Column(db.Float)
    relevance = db.Column(db.Float)
    intent = db.Column(db.Float)
    urgency = db.Column(db.Float)

    ai_reply = db.Column(db.Text)
    status = db.Column(db.String(50), default='new')
    persona_used = db.Column(db.String(50))

class ActivePersona(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    persona_id = db.Column(db.Integer)

class DiscoveryConfig(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    subreddits = db.Column(db.Text)
    keywords = db.Column(db.Text)
    competitors = db.Column(db.Text)
    priority = db.Column(db.String(50))
    scope = db.Column(db.String(50))
    active = db.Column(db.Boolean, default=False)

class Prompt(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    type = db.Column(db.String(50))   # analysis / reply
    content = db.Column(db.Text)
    active = db.Column(db.Boolean, default=False)

class PostDraft(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    subreddit = db.Column(db.String(120))
    title = db.Column(db.String(300))
    content = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)