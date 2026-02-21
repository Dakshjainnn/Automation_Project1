from models import db, Persona

def seed_personas():
    if Persona.query.count()==0:
        p1 = Persona(name="Ashwin (CAT Mentor)", tone="Structured", expertise="Quant Strategy", writing="Direct style")
        p2 = Persona(name="Riya (CAT’26 Aspirant)", tone="Curious", expertise="Consistency", writing="Learner voice")
        db.session.add_all([p1,p2])
        db.session.commit()