"""Load enriched POSTECH course and lab resources from processed JSONL files."""

import json
from pathlib import Path
from typing import List, Dict

# Resolve paths relative to the repo root (two levels up from this file)
_BACKEND_DIR = Path(__file__).parent.parent.parent
_REPO_ROOT = _BACKEND_DIR.parent
_COURSES_FILE = _REPO_ROOT / "data/processed/postech/courses.jsonl"
_LABS_FILE = _REPO_ROOT / "data/processed/postech/labs.jsonl"

_cache: List[Dict] | None = None


def _load_jsonl(path: Path) -> List[Dict]:
    records = []
    if not path.exists():
        print(f"⚠️  Data file not found: {path}")
        return records
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    records.append(json.loads(line))
                except json.JSONDecodeError as e:
                    print(f"⚠️  Skipping malformed line in {path.name}: {e}")
    return records


def get_resources() -> List[Dict]:
    """Return all resources (courses + labs), cached after first load."""
    global _cache
    if _cache is not None:
        return _cache

    courses = _load_jsonl(_COURSES_FILE)
    labs = _load_jsonl(_LABS_FILE)

    if not courses and not labs:
        print("⚠️  No data found — using fallback dummy resource")
        _cache = _get_fallback()
        return _cache

    print(f"✅ Loaded {len(courses)} courses + {len(labs)} labs")
    _cache = courses + labs
    return _cache


def _get_fallback() -> List[Dict]:
    return [
        {
            "id": "COURSE_FALLBACK",
            "type": "course",
            "name": "Machine Learning",
            "description": "Supervised/unsupervised/reinforcement learning theory and practice.",
            "prerequisites": [],
            "l2_domains": ["ml_ai", "stats_prob"],
            "fdv_profile": {
                "maslow": {"self_actualization": 0.8, "esteem": 0.65, "belonging": 0.2, "safety": 0.2},
                "riasec": {"R": 0.1, "I": 0.9, "A": 0.3, "S": 0.15, "E": 0.3, "C": 0.75},
                "sdt": {"autonomy": 0.6, "competence": 0.9, "relatedness": 0.2},
                "career_anchors": {"technical": 0.85, "managerial": 0.1, "autonomy": 0.65,
                                   "security": 0.2, "entrepreneurial": 0.4, "social": 0.3,
                                   "challenge": 0.8, "lifestyle": 0.4},
            },
        }
    ]
