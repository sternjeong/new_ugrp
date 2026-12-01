"""FDV (Fundamental Desire Vector) data model and vector conversion utilities."""
from dataclasses import dataclass, field
from typing import Optional
import numpy as np

FDV_DIMS_ORDERED = [
    # Maslow (4)
    "maslow_self_actualization", "maslow_esteem", "maslow_belonging", "maslow_safety",
    # RIASEC (6)
    "riasec_R", "riasec_I", "riasec_A", "riasec_S", "riasec_E", "riasec_C",
    # SDT (3)
    "sdt_autonomy", "sdt_competence", "sdt_relatedness",
    # Career Anchors (8)
    "ca_technical", "ca_managerial", "ca_autonomy", "ca_security",
    "ca_entrepreneurial", "ca_social", "ca_challenge", "ca_lifestyle",
]

N_FDV_DIMS = len(FDV_DIMS_ORDERED)  # 21


@dataclass
class FDV:
    maslow: dict = field(default_factory=lambda: {
        "self_actualization": 0.5, "esteem": 0.5, "belonging": 0.5, "safety": 0.5,
    })
    riasec: dict = field(default_factory=lambda: {
        "R": 0.5, "I": 0.5, "A": 0.5, "S": 0.5, "E": 0.5, "C": 0.5,
    })
    sdt: dict = field(default_factory=lambda: {
        "autonomy": 0.5, "competence": 0.5, "relatedness": 0.5,
    })
    career_anchors: dict = field(default_factory=lambda: {
        "technical": 0.5, "managerial": 0.5, "autonomy": 0.5, "security": 0.5,
        "entrepreneurial": 0.5, "social": 0.5, "challenge": 0.5, "lifestyle": 0.5,
    })
    happiness_anchors: list[str] = field(default_factory=list)
    update_log: dict = field(default_factory=dict)

    def to_vector(self) -> np.ndarray:
        return np.array([
            self.maslow["self_actualization"], self.maslow["esteem"],
            self.maslow["belonging"], self.maslow["safety"],
            self.riasec["R"], self.riasec["I"], self.riasec["A"],
            self.riasec["S"], self.riasec["E"], self.riasec["C"],
            self.sdt["autonomy"], self.sdt["competence"], self.sdt["relatedness"],
            self.career_anchors["technical"], self.career_anchors["managerial"],
            self.career_anchors["autonomy"], self.career_anchors["security"],
            self.career_anchors["entrepreneurial"], self.career_anchors["social"],
            self.career_anchors["challenge"], self.career_anchors["lifestyle"],
        ], dtype=float)

    def to_dict(self) -> dict:
        return {
            "maslow": self.maslow,
            "riasec": self.riasec,
            "sdt": self.sdt,
            "career_anchors": self.career_anchors,
            "happiness_anchors": self.happiness_anchors,
        }

    @classmethod
    def from_profile(cls, profile: dict) -> "FDV":
        """Create FDV from a pre-defined profile dict (used for career type matching)."""
        return cls(
            maslow=profile["maslow"],
            riasec=profile["riasec"],
            sdt=profile["sdt"],
            career_anchors=profile["career_anchors"],
        )


def profile_to_vector(profile: dict) -> np.ndarray:
    """Convert a resource/career FDV profile dict to a 21-dim numpy vector."""
    return FDV.from_profile(profile).to_vector()


def cosine_sim(a: np.ndarray, b: np.ndarray) -> float:
    norm_a = np.linalg.norm(a)
    norm_b = np.linalg.norm(b)
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return float(np.dot(a, b) / (norm_a * norm_b))


def clamp(v: float) -> float:
    return max(0.0, min(1.0, v))


def apply_riasec_boost(fdv: FDV, boost: dict[str, float]) -> None:
    """Apply a RIASEC boost dict to FDV in-place (Phase 0 domain selection)."""
    for dim, delta in boost.items():
        current = fdv.riasec[dim]
        fdv.riasec[dim] = clamp(current + delta * 0.5)
