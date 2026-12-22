from pathlib import Path
from uuid import uuid4
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session
from sqlalchemy import desc
from .database import get_db
from .models import User, Project, Proposal, Gig, WorkSubmission, WorkAttachment, Notification, Review
from .schemas import RegisterIn, LoginIn, ProjectIn, ProposalIn, GigIn, UserOut
from .security import hash_password, verify_password, create_token, current_user, require_roles

api = APIRouter(prefix="/api")
UPLOAD_DIR = Path(__file__).resolve().parent.parent / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".webp", ".zip", ".doc", ".docx", ".ppt", ".pptx", ".txt", ".csv"}

def notify(db: Session, user_id: int, title: str, message: str, link: str = ""):
    db.add(Notification(user_id=user_id, title=title, message=message, link=link))

def submission_payload(row):
    return {
        "id": row.id, "message": row.message, "deliverable_url": row.deliverable_url,
        "status": row.status, "submitted_at": row.submitted_at,
        "attachments": [{
            "id": a.id, "name": a.original_name, "size": a.size,
            "url": f"/uploads/{a.stored_name}"
        } for a in row.attachments]
    }

@api.post("/auth/register")
def register(data: RegisterIn, db: Session = Depends(get_db)):
    if data.role not in ("student", "client"):
        raise HTTPException(400, "Choose student or client role")
    if db.query(User).filter(User.email == data.email).first():
        raise HTTPException(409, "An account with this email already exists")
    user = User(name=data.name, email=data.email, password_hash=hash_password(data.password), role=data.role)
    db.add(user); db.commit(); db.refresh(user)
    return {"access_token": create_token(user), "token_type": "bearer", "user": UserOut.model_validate(user)}

@api.post("/auth/login")
def login(data: LoginIn, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == data.email).first()
    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(401, "Email or password is incorrect")
    return {"access_token": create_token(user), "token_type": "bearer", "user": UserOut.model_validate(user)}

@api.get("/auth/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user

@api.patch("/users/me", response_model=UserOut)
def update_me(data: dict, user: User = Depends(current_user), db: Session = Depends(get_db)):
    for field in ("name", "headline", "bio", "skills"):
        if field in data:
            setattr(user, field, str(data[field])[:2000])
    db.commit(); db.refresh(user)
    return user

@api.get("/projects")
def list_projects(q: str = "", category: str = "", db: Session = Depends(get_db)):
    query = db.query(Project).filter(Project.status == "open")
    if q:
        query = query.filter(Project.title.ilike(f"%{q}%") | Project.description.ilike(f"%{q}%"))
    if category:
        query = query.filter(Project.category == category)
    return [{"id": p.id, "title": p.title, "description": p.description, "category": p.category,
             "budget": p.budget, "deadline": p.deadline, "status": p.status,
             "owner": p.owner.name, "owner_id": p.owner_id, "created_at": p.created_at}
            for p in query.order_by(desc(Project.created_at)).all()]

@api.post("/projects")
def create_project(data: ProjectIn, user: User = Depends(require_roles("client", "admin")), db: Session = Depends(get_db)):
    project = Project(**data.model_dump(), owner_id=user.id)
    db.add(project); db.commit(); db.refresh(project)
    return {"id": project.id, "message": "Project published"}

@api.get("/projects/mine")
def my_projects(user: User = Depends(current_user), db: Session = Depends(get_db)):
    if user.role == "client":
        projects = db.query(Project).filter(Project.owner_id == user.id).all()
    elif user.role == "admin":
        projects = db.query(Project).all()
    else:
        projects = db.query(Project).join(Proposal).filter(Proposal.student_id == user.id).all()
    return [{"id": p.id, "title": p.title, "category": p.category, "budget": p.budget,
             "status": p.status, "owner": p.owner.name} for p in projects]

@api.post("/projects/{project_id}/proposals")
def submit_proposal(project_id: int, data: ProposalIn, user: User = Depends(require_roles("student")), db: Session = Depends(get_db)):
    project = db.get(Project, project_id)
    if not project or project.status != "open":
        raise HTTPException(404, "Project is not available")
    if project.owner_id == user.id:
        raise HTTPException(400, "You cannot apply to your own project")
    if db.query(Proposal).filter_by(project_id=project_id, student_id=user.id).first():
        raise HTTPException(409, "You have already submitted a proposal")
    db.add(Proposal(**data.model_dump(), project_id=project_id, student_id=user.id))
    notify(db, project.owner_id, "New proposal received", f"{user.name} applied to {project.title}.", "/manage")
    db.commit()
    return {"message": "Proposal submitted"}

@api.get("/proposals/mine")
def my_proposals(user: User = Depends(require_roles("student")), db: Session = Depends(get_db)):
    rows = db.query(Proposal).filter(Proposal.student_id == user.id).order_by(desc(Proposal.created_at)).all()
    return [{"id": p.id, "project_id": p.project_id, "project_title": p.project.title,
             "bid": p.bid, "status": p.status, "cover_letter": p.cover_letter} for p in rows]


@api.get("/projects/{project_id}/proposals")
def project_proposals(project_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    if user.role != "admin" and project.owner_id != user.id:
        raise HTTPException(403, "Only the project owner can review proposals")
    return [{"id": p.id, "student": p.student.name, "student_id": p.student_id,
             "bid": p.bid, "cover_letter": p.cover_letter, "status": p.status}
            for p in db.query(Proposal).filter(Proposal.project_id == project_id).all()]

@api.patch("/proposals/{proposal_id}/accept")
def accept_proposal(proposal_id: int, user: User = Depends(require_roles("client", "admin")), db: Session = Depends(get_db)):
    proposal = db.get(Proposal, proposal_id)
    if not proposal:
        raise HTTPException(404, "Proposal not found")
    if user.role != "admin" and proposal.project.owner_id != user.id:
        raise HTTPException(403, "Only the project owner can accept this proposal")
    if proposal.project.status != "open":
        raise HTTPException(409, "This project has already been assigned")
    proposal.status = "accepted"
    proposal.project.status = "in_progress"
    notify(db, proposal.student_id, "Proposal accepted",
           f"{user.name} accepted your proposal for {proposal.project.title}. You can now deliver the work.", "/my-work")
    competing = db.query(Proposal).filter(
        Proposal.project_id == proposal.project_id,
        Proposal.id != proposal.id,
        Proposal.status == "pending"
    ).all()
    for other in competing:
        other.status = "declined"
        notify(db, other.student_id, "Project filled",
               f"The client selected another freelancer for {proposal.project.title}.", "/my-proposals")
    db.commit()
    return {"message": "Freelancer hired"}

@api.get("/work/mine")
def my_accepted_work(user: User = Depends(require_roles("student")), db: Session = Depends(get_db)):
    rows = db.query(Proposal).filter(Proposal.student_id == user.id, Proposal.status == "accepted").order_by(desc(Proposal.created_at)).all()
    result = []
    for proposal in rows:
        submission = db.query(WorkSubmission).filter_by(proposal_id=proposal.id).first()
        review = db.query(Review).filter_by(project_id=proposal.project_id).first()
        result.append({
            "proposal_id": proposal.id, "project_id": proposal.project_id,
            "project_title": proposal.project.title, "project_description": proposal.project.description,
            "category": proposal.project.category, "budget": proposal.project.budget,
            "bid": proposal.bid, "deadline": proposal.project.deadline,
            "client": proposal.project.owner.name, "project_status": proposal.project.status,
            "submission": None if not submission else submission_payload(submission),
            "review": None if not review else {"rating": review.rating, "comment": review.comment}
        })
    return result

@api.post("/work/{proposal_id}/submit")
def submit_work(proposal_id: int, data: dict, user: User = Depends(require_roles("student")), db: Session = Depends(get_db)):
    proposal = db.get(Proposal, proposal_id)
    if not proposal or proposal.student_id != user.id or proposal.status != "accepted":
        raise HTTPException(404, "Accepted project not found in your work")
    if proposal.project.status == "completed":
        raise HTTPException(409, "This project is already completed")
    message = str(data.get("message", "")).strip()
    deliverable_url = str(data.get("deliverable_url", "")).strip()
    if len(message) < 20:
        raise HTTPException(422, "Please provide at least 20 characters describing your completed work")
    if len(deliverable_url) > 500:
        raise HTTPException(422, "Deliverable link is too long")
    if deliverable_url and not deliverable_url.startswith(("https://", "http://")):
        raise HTTPException(422, "Deliverable link must start with http:// or https://")
    submission = db.query(WorkSubmission).filter_by(proposal_id=proposal.id).first()
    if submission:
        if submission.status == "approved":
            raise HTTPException(409, "Approved work cannot be changed")
        submission.message = message
        submission.deliverable_url = deliverable_url
        submission.status = "resubmitted"
        submission.submitted_at = __import__("datetime").datetime.utcnow()
    else:
        submission = WorkSubmission(proposal_id=proposal.id, message=message, deliverable_url=deliverable_url)
        db.add(submission)
    notify(db, proposal.project.owner_id, "Work submitted", f"{user.name} submitted work for {proposal.project.title}.", "/manage")
    db.commit()
    return {"message": "Your work has been submitted to the client"}

@api.post("/work/{proposal_id}/attachments")
async def upload_work_attachment(proposal_id: int, user: User = Depends(require_roles("student")),
                                 db: Session = Depends(get_db), file: UploadFile = File(...)):
    proposal = db.get(Proposal, proposal_id)
    if not proposal or proposal.student_id != user.id or proposal.status != "accepted":
        raise HTTPException(404, "Accepted project not found")
    submission = db.query(WorkSubmission).filter_by(proposal_id=proposal_id).first()
    if not submission or submission.status == "approved":
        raise HTTPException(409, "Submit work before attaching files; approved work is locked")
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(415, "Unsupported file type")
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if not content:
        raise HTTPException(400, "The uploaded file is empty")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Each attachment must be 10 MB or smaller")
    stored = f"{uuid4().hex}{suffix}"
    target = UPLOAD_DIR / stored
    target.write_bytes(content)
    attachment = WorkAttachment(submission_id=submission.id, original_name=(file.filename or "attachment")[:255],
                                stored_name=stored, content_type=file.content_type or "application/octet-stream",
                                size=len(content))
    db.add(attachment); db.commit(); db.refresh(attachment)
    return {"id": attachment.id, "name": attachment.original_name, "size": attachment.size, "url": f"/uploads/{stored}"}

@api.get("/projects/{project_id}/submissions")
def project_submissions(project_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    if user.role != "admin" and project.owner_id != user.id:
        raise HTTPException(403, "Only the project owner can view submitted work")
    rows = db.query(WorkSubmission).join(Proposal).filter(Proposal.project_id == project_id).all()
    return [{"id": row.id, "proposal_id": row.proposal_id, "student": row.proposal.student.name,
             "student_id": row.proposal.student_id, "message": row.message,
             "deliverable_url": row.deliverable_url, "status": row.status,
             "submitted_at": row.submitted_at,
             "review": (lambda r: None if not r else {"rating": r.rating, "comment": r.comment})(
                 db.query(Review).filter_by(project_id=project_id).first()),
             "attachments": [{"id": a.id, "name": a.original_name, "size": a.size, "url": f"/uploads/{a.stored_name}"} for a in row.attachments]}
            for row in rows]

@api.patch("/submissions/{submission_id}/review")
def review_submission(submission_id: int, data: dict, user: User = Depends(require_roles("client", "admin")), db: Session = Depends(get_db)):
    submission = db.get(WorkSubmission, submission_id)
    if not submission:
        raise HTTPException(404, "Submission not found")
    project = submission.proposal.project
    if user.role != "admin" and project.owner_id != user.id:
        raise HTTPException(403, "Only the project owner can review this submission")
    action = data.get("action")
    if action not in ("approve", "request_revision"):
        raise HTTPException(422, "Action must be approve or request_revision")
    if submission.status == "approved":
        raise HTTPException(409, "This submission has already been approved")
    if action == "approve":
        submission.status = "approved"
        project.status = "completed"
        title, msg = "Work approved", f"Your work for {project.title} was approved. The project is complete."
    else:
        reason = str(data.get("reason", "")).strip()
        if len(reason) < 5:
            raise HTTPException(422, "Please explain what needs revision (at least 5 characters)")
        submission.status = "revision_requested"
        title, msg = "Revision requested", f"Your client requested changes to {project.title}: {reason}"
    notify(db, submission.proposal.student_id, title, msg, "/my-work")
    db.commit()
    return {"message": "Submission approved and project completed" if action == "approve" else "Revision request sent"}

@api.post("/projects/{project_id}/reviews")
def create_review(project_id: int, data: dict, user: User = Depends(require_roles("client")), db: Session = Depends(get_db)):
    project = db.get(Project, project_id)
    if not project or project.owner_id != user.id:
        raise HTTPException(404, "Project not found")
    if project.status != "completed":
        raise HTTPException(409, "You can review a project after approving its delivery")
    proposal = db.query(Proposal).filter_by(project_id=project_id, status="accepted").first()
    if not proposal:
        raise HTTPException(409, "No accepted freelancer was found")
    if db.query(Review).filter_by(project_id=project_id).first():
        raise HTTPException(409, "A review already exists for this project")
    rating = int(data.get("rating", 0))
    comment = str(data.get("comment", "")).strip()
    if rating < 1 or rating > 5:
        raise HTTPException(422, "Rating must be between 1 and 5")
    review = Review(project_id=project_id, student_id=proposal.student_id, client_id=user.id,
                    rating=rating, comment=comment[:1500])
    db.add(review)
    notify(db, proposal.student_id, "New client review", f"You received a {rating}-star review for {project.title}.", "/my-work")
    db.commit()
    return {"message": "Review published"}

@api.get("/reviews/mine")
def my_reviews(user: User = Depends(require_roles("student")), db: Session = Depends(get_db)):
    rows = db.query(Review).filter_by(student_id=user.id).order_by(desc(Review.created_at)).all()
    return [{"project_id": r.project_id, "project_title": r.project.title, "rating": r.rating,
             "comment": r.comment, "client": r.client.name, "created_at": r.created_at} for r in rows]

@api.get("/notifications")
def list_notifications(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.query(Notification).filter_by(user_id=user.id).order_by(desc(Notification.created_at)).limit(50).all()
    return [{"id": n.id, "title": n.title, "message": n.message, "link": n.link,
             "is_read": n.is_read, "created_at": n.created_at} for n in rows]

@api.patch("/notifications/{notification_id}/read")
def mark_notification_read(notification_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    row = db.get(Notification, notification_id)
    if not row or row.user_id != user.id:
        raise HTTPException(404, "Notification not found")
    row.is_read = True
    db.commit()
    return {"message": "Notification marked as read"}

@api.patch("/notifications/read-all")
def mark_all_notifications_read(user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.query(Notification).filter_by(user_id=user.id, is_read=False).update({"is_read": True})
    db.commit()
    return {"message": "Notifications marked as read"}

@api.get("/gigs")
def list_gigs(db: Session = Depends(get_db)):
    return [{"id": g.id, "title": g.title, "description": g.description, "category": g.category,
             "price": g.price, "owner": g.owner.name, "owner_id": g.owner_id}
            for g in db.query(Gig).order_by(desc(Gig.created_at)).all()]

@api.post("/gigs")
def create_gig(data: GigIn, user: User = Depends(require_roles("student")), db: Session = Depends(get_db)):
    gig = Gig(**data.model_dump(), owner_id=user.id)
    db.add(gig); db.commit()
    return {"message": "Service published"}

@api.get("/admin/overview")
def admin_overview(user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    return {"users": db.query(User).count(), "students": db.query(User).filter_by(role="student").count(),
            "clients": db.query(User).filter_by(role="client").count(), "projects": db.query(Project).count(),
            "open_projects": db.query(Project).filter_by(status="open").count(),
            "proposals": db.query(Proposal).count(),
            "completed_projects": db.query(Project).filter_by(status="completed").count(),
            "pending_submissions": db.query(WorkSubmission).filter(WorkSubmission.status.in_(["submitted", "resubmitted"])).count()}

@api.get("/admin/users")
def admin_users(user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    return [{"id": u.id, "name": u.name, "email": u.email, "role": u.role}
            for u in db.query(User).order_by(User.id).all()]

@api.patch("/admin/projects/{project_id}/moderate")
def moderate_project(project_id: int, status: str, user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    if status not in ("open", "in_progress", "completed", "closed"):
        raise HTTPException(400, "Invalid project status")
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    project.status = status; db.commit()
    return {"message": "Project status updated"}
