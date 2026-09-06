"""In-memory session store for MVP (no DB required)."""
import uuid
from dataclasses import dataclass, field
from ..core.fdv_model import FDV

_sessions: dict[str, "Session"] = {}


@dataclass
class Session:
    session_id: str
    fdv: FDV = field(default_factory=FDV)
    domain_l1: list[str] = field(default_factory=list)
    domain_l2: list[str] = field(default_factory=list)
    ucp: dict = field(default_factory=dict)
    answers: list[dict] = field(default_factory=list)
    phase: int = 0  # 0=domain, 1=interview, 2=fdv_review, 4=report
    report_text: str = ""
    completed_courses: list[str] = field(default_factory=list)
    experience_activities: list[dict] = field(default_factory=list)


def create_session() -> Session:
    sid = str(uuid.uuid4())
    s = Session(session_id=sid)
    _sessions[sid] = s
    return s


def get_session(session_id: str) -> Session | None:
    return _sessions.get(session_id)


def require_session(session_id: str) -> Session:
    from fastapi import HTTPException
    s = get_session(session_id)
    if s is None:
        raise HTTPException(status_code=404, detail=f"Session {session_id} not found (서버가 재시작되었을 수 있습니다)")
    return s
