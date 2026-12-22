# SkillBridge — Student Freelance Platform

Full-stack student freelance marketplace for the Software Development and System Design course.

## Features

- **Roles:** Student, Client and Admin; backend role checks and record ownership checks.
- **Marketplace:** project discovery, proposals, service listings and client project management.
- **Delivery lifecycle:** proposal → accepted → in progress → submitted → revision requested / approved → completed.
- **Attachments:** students can attach PDF, image, ZIP, Office, TXT and CSV deliverables (10 MB per file).
- **Notifications:** new proposals, accepted work, submitted work, revision requests, approvals and reviews.
- **Ratings:** clients can rate a freelancer after approving the final submission.
- **Admin:** platform metrics, member list and project moderation.
- Responsive React UI with the existing SkillBridge visual language and CSS animations.

## Stack
React + TypeScript + Vite · FastAPI · SQLAlchemy · SQLite locally / PostgreSQL in Docker · JWT · Docker Compose · Nginx.

## Local development (Windows PowerShell)

Terminal 1 — backend:
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:SEED_DEMO_DATA="true"
uvicorn app.main:app --reload
```
API: http://127.0.0.1:8000 · Swagger: http://127.0.0.1:8000/docs

Terminal 2 — frontend:
```powershell
cd frontend
npm install
npm run dev
```
Open http://localhost:5173. Vite proxies `/api` and `/uploads` to the local backend.

## Demo accounts
Local demo data is enabled only when `SEED_DEMO_DATA=true`. All demo accounts use `Student@123`:
- Admin: `admin@skillbridge.local`
- Student: `student@skillbridge.local`
- Client: `client@skillbridge.local`

Do not enable demo seeding in a public deployment.

## Docker deployment (PostgreSQL + Nginx)

Requirements: Docker Engine/Desktop with Compose v2.

1. Copy `.env.production.example` to `.env`.
2. Generate strong secrets; do not use the example values:
   - `SECRET_KEY`: a cryptographically random value of at least 32 bytes.
   - `POSTGRES_PASSWORD`: a separate strong database password.
3. Set `CORS_ORIGINS` to the exact public site origin (for example `https://your-domain.example`).
4. Keep `SEED_DEMO_DATA=false` in production.
5. Start:
```bash
docker compose up --build -d
docker compose ps
docker compose logs -f backend
```
The app is served on `http://localhost:8080` by default. Put a TLS reverse proxy (Caddy, Traefik or a managed load balancer) in front for HTTPS before public use.

Stop:
```bash
docker compose down
```
Data persists in named PostgreSQL and uploads volumes. To remove all persistent data too:
```bash
docker compose down -v
```
**Warning:** `down -v` permanently deletes the database and uploaded files.

## Workflow
1. Client creates a project.
2. Student submits a proposal.
3. Client accepts one proposal; competing proposals are declined.
4. Student submits a summary, optional external link and optional attachments.
5. Client approves the delivery or requests revisions with a reason.
6. Approval completes the project; client can then rate the freelancer.
7. Notifications appear from the bell in the application header.

## API overview
- `/api/auth/*` authentication
- `/api/projects` project listings and creation
- `/api/projects/{id}/proposals` client proposal review
- `/api/proposals/{id}/accept` hiring
- `/api/work/mine` student accepted work
- `/api/work/{proposal_id}/submit` delivery
- `/api/work/{proposal_id}/attachments` upload attachments
- `/api/submissions/{id}/review` approve / request revision
- `/api/projects/{id}/reviews` client rating
- `/api/notifications` user notifications
- `/api/admin/*` administrator endpoints

## Important deployment notes

This is a deployable academic project, not a fully audited commercial marketplace. Before accepting real users or money:
- Configure HTTPS and a domain; keep secrets out of source control.
- Add a managed object store and malware scanning for uploaded files.
- Add database migrations (Alembic) before future schema changes; `create_all` creates new tables but does not alter existing tables.
- Add rate limiting, email verification, password reset, audit logging and backups.
- Consider replacing browser localStorage JWT storage with secure, HttpOnly cookies and CSRF protection.
- Add automated tests and monitor application logs.
- Payments/escrow are not included; project budgets and bids are informational only.

## Structure
- `frontend/src`: React pages, components, API client and CSS.
- `backend/app`: FastAPI routes, SQLAlchemy models, schemas, auth and uploads.
- `docker-compose.yml`: PostgreSQL, backend and Nginx frontend.
