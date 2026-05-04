"""Load actual curriculum data from JSONL files."""

import json
from pathlib import Path
from typing import List, Dict


def load_curriculum_data(curriculum_dir: str = "data/processed/postech/curriculum") -> List[Dict]:
    """
    Load curriculum data from JSONL files in the specified directory.
    
    Returns a list of course resources in the format compatible with matching.py.
    Each course gets a default FDV profile that will be refined with embeddings later.
    """
    courses = []
    curriculum_path = Path(curriculum_dir)
    
    if not curriculum_path.exists():
        print(f"⚠️  Curriculum directory not found: {curriculum_dir}")
        return courses
    
    # Find all JSONL files
    jsonl_files = list(curriculum_path.glob("*.jsonl"))
    
    if not jsonl_files:
        print(f"⚠️  No JSONL files found in {curriculum_dir}")
        return courses
    
    for jsonl_file in jsonl_files:
        print(f"📖 Loading {jsonl_file.name}...")
        with open(jsonl_file, 'r', encoding='utf-8') as f:
            for line_num, line in enumerate(f, 1):
                try:
                    course_data = json.loads(line.strip())
                    
                    # Transform JSONL format to resource format
                    resource = {
                        "id": course_data.get("course_id") or f"COURSE_{len(courses):04d}",
                        "type": "course",
                        "name": course_data.get("course_title", "Unknown Course"),
                        "description": course_data.get("description", ""),
                        "prerequisites": course_data.get("prerequisites", []),
                        "l2_domains": course_data.get("l2_domains", []),  # Will be set by enrichment process
                        # Default FDV profile - to be refined with embeddings
                        "fdv_profile": {
                            "maslow": {
                                "self_actualization": 0.5,
                                "esteem": 0.5,
                                "belonging": 0.3,
                                "safety": 0.4
                            },
                            "riasec": {
                                "R": 0.3,
                                "I": 0.6,
                                "A": 0.3,
                                "S": 0.3,
                                "E": 0.2,
                                "C": 0.5
                            },
                            "sdt": {
                                "autonomy": 0.5,
                                "competence": 0.7,
                                "relatedness": 0.3
                            },
                            "career_anchors": {
                                "technical": 0.7,
                                "managerial": 0.2,
                                "autonomy": 0.5,
                                "security": 0.3,
                                "entrepreneurial": 0.2,
                                "social": 0.2,
                                "challenge": 0.6,
                                "lifestyle": 0.4
                            }
                        }
                    }
                    courses.append(resource)
                except json.JSONDecodeError as e:
                    print(f"  ⚠️  Error parsing line {line_num}: {e}")
    
    print(f"✅ Loaded {len(courses)} courses total")
    return courses


def load_labs_specializations(labs_dir: str = "data/processed/postech/labs") -> List[Dict]:
    """
    Load lab/research specialization data from JSONL.
    
    Returns specialization data for later enrichment.
    """
    specializations = []
    labs_path = Path(labs_dir)
    
    if not labs_path.exists():
        print(f"⚠️  Labs directory not found: {labs_dir}")
        return specializations
    
    # Look for specializations JSONL file
    spec_file = labs_path / "postech_labs_specializations.jsonl"
    
    if not spec_file.exists():
        print(f"⚠️  Specializations file not found: {spec_file}")
        return specializations
    
    with open(spec_file, 'r', encoding='utf-8') as f:
        for line in f:
            try:
                spec_data = json.loads(line.strip())
                specializations.append(spec_data)
            except json.JSONDecodeError:
                continue
    
    print(f"✅ Loaded {len(specializations)} lab specializations")
    return specializations


def get_resources() -> List[Dict]:
    """
    Main function to get all resources (courses + labs).
    Currently returns curriculum courses, labs support to be added.
    """
    courses = load_curriculum_data()
    
    # Future: labs specializations will be added as separate resource type
    # labs = load_labs_specializations()
    
    return courses if courses else _get_fallback_resources()


def _get_fallback_resources() -> List[Dict]:
    """Fallback dummy resources if data loading fails."""
    print("⚠️  Using fallback dummy resources")
    return [
        {
            "id": "CSED490",
            "type": "course",
            "name": "Machine Learning",
            "description": "Supervised/unsupervised/reinforcement learning theory and practice. Optimization, probabilistic models, deep learning architectures.",
            "prerequisites": [],
            "l2_domains": ["ml_ai", "stats_prob", "theory_cs"],
            "fdv_profile": {
                "maslow": {"self_actualization": 0.8, "esteem": 0.65, "belonging": 0.2, "safety": 0.2},
                "riasec": {"R": 0.1, "I": 0.9, "A": 0.3, "S": 0.15, "E": 0.3, "C": 0.75},
                "sdt": {"autonomy": 0.6, "competence": 0.9, "relatedness": 0.2},
                "career_anchors": {
                    "technical": 0.85, "managerial": 0.1, "autonomy": 0.65,
                    "security": 0.2, "entrepreneurial": 0.4, "social": 0.3,
                    "challenge": 0.8, "lifestyle": 0.4
                }
            }
        }
    ]
