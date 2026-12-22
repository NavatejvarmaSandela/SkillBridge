import os
from dotenv import load_dotenv
load_dotenv()
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from .database import Base, engine, SessionLocal
from .routes import api, UPLOAD_DIR
from .seed import seed

app = FastAPI(title="SkillBridge API", version="2.0.0",
              description="Student freelance marketplace with role-based permissions and project delivery workflow.")
origins = [x.strip() for x in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",") if x.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins,
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
app.include_router(api)
app.mount("/uploads", StaticFiles(directory=str(UPLOAD_DIR)), name="uploads")

@app.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)
    if os.getenv("SEED_DEMO_DATA", "true").lower() == "true":
        with SessionLocal() as db:
            seed(db)

@app.get("/")
def root():
    return {"name": "SkillBridge API", "docs": "/docs", "status": "running", "version": "2.0.0"}

@app.get("/health")
def health():
    return {"status": "ok"}
