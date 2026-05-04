"""FastAPI application entry point."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

load_dotenv()

from .routers import interview, report

app = FastAPI(title="3분커리 API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:4173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(interview.router)
app.include_router(report.router)


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "3분커리 API"}


@app.get("/api/domains")
def get_domains():
    from .data.domain_tree import DOMAIN_TREE
    return {"domains": DOMAIN_TREE}
