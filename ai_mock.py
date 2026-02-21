def generate_reply(post, persona):
    
    tone = {
        "Founder Persona":
        f"As a founder, I'd suggest looking at scalable automation here. {post}",

        "Developer Persona":
        f"From a technical POV, you might want an API-first automation stack for this: {post}",

        "Marketer Persona":
        f"This is a classic GTM discovery issue — try lifecycle automation here: {post}"
    }

    return tone.get(persona, f"{persona}: {post}")