from models import db, Opportunity
import random
import time

def simulate_discovery():

    print("🚨 DISCOVERY ENGINE TRIGGERED")

    mock_posts = [
        {
            "title": "Looking for a CRM that integrates with WhatsApp",
            "content": "We run a small D2C brand and need CRM suggestions.",
            "subreddit": "r/startups",
            "author": "user_123"
        }
    ]

    for post in mock_posts:

        print("🚨 INSERTING POST")

        opp = Opportunity(
            title = post["title"],
            content = post["content"],
            subreddit = post["subreddit"],
            author = post["author"],
            permalink = "https://reddit.com/mock",
            created_utc = int(time.time()),

            ai_score = 88,
            relevance = 70,
            intent = 65,
            urgency = 55,

            ai_reply = "Simulated reply",
            status = "new",
            persona_used = "Default Persona"
        )

        db.session.add(opp)

    db.session.commit()

    print("🚨 DB COMMIT DONE")