from sqlalchemy.orm import Session
from .models import User, Project, Gig
from .security import hash_password

def seed(db: Session):
    if db.query(User).first():
        return
    admin = User(name="SkillBridge Admin", email="admin@skillbridge.local",
                 password_hash=hash_password("Student@123"), role="admin",
                 headline="Platform administrator")
    student = User(name="Aarav Sharma", email="student@skillbridge.local",
                   password_hash=hash_password("Student@123"), role="student",
                   headline="Full-stack developer • CS student",
                   bio="I build thoughtful web experiences and useful tools.",
                   skills="React, Python, UI Design, FastAPI")
    client = User(name="Maya Projects", email="client@skillbridge.local",
                  password_hash=hash_password("Student@123"), role="client",
                  headline="Founder • Early-stage products")
    db.add_all([admin, student, client])
    db.commit()
    db.refresh(student); db.refresh(client)
    db.add_all([
        Project(title="Build a landing page for a campus startup",
                description="Design and develop a responsive landing page with a clear value proposition, feature sections and a contact form.",
                category="Web Development", budget=6500, deadline="2026-12-15", owner_id=client.id),
        Project(title="Create a student event poster system",
                description="Create a small web interface to generate consistent promotional posters for student events.",
                category="UI / UX", budget=3500, deadline="2026-12-10", owner_id=client.id),
        Gig(title="I will build a clean React dashboard",
            description="Responsive React dashboards with reusable components, charts and thoughtful interaction details.",
            category="Web Development", price=2500, owner_id=student.id),
    ])
    db.commit()
