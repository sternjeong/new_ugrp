#!/usr/bin/env python3
"""
POSTECH data enrichment pipeline.

Input:
  data/processed/postech/curriculum/postech_curriculum_data.jsonl  (491 courses)
  data/raw/postech/labs/2026_postech_admission_guide_engineering.md

Output:
  data/processed/postech/courses.jsonl   (courses with l2_domains + fdv_profile)
  data/processed/postech/labs.jsonl      (research groups with l2_domains + fdv_profile)
"""

import json
import re
from pathlib import Path

ROOT = Path(__file__).parent.parent
CURRICULUM_SRC = ROOT / "data/processed/postech/curriculum/postech_curriculum_data.jsonl"
LABS_SRC = ROOT / "data/raw/postech/labs/2026_postech_admission_guide_engineering.md"
OUT_COURSES = ROOT / "data/processed/postech/courses.jsonl"
OUT_LABS = ROOT / "data/processed/postech/labs.jsonl"

# ─── Keyword → L2 domain mapping ─────────────────────────────────────────────
# Each tuple: (keyword_list, l2_key)  — first match wins per-keyword
KEYWORD_L2: list[tuple[list[str], str]] = [
    (["machine learning", "deep learning", "neural network", "reinforcement learning",
      "computer vision", "natural language processing", "generative model", "diffusion",
      "transformer", "large language model", "llm", "object detection", "image recognition",
      "speech recognition", "convolutional", "recurrent", "attention mechanism",
      "foundation model", "representation learning", "transfer learning",
      "machine intelligence", "artificial intelligence", "ai system",
      "컴퓨터비전", "기계학습", "딥러닝", "자연어처리", "인공지능"], "ml_ai"),

    (["operating system", "distributed system", "network security", "cybersecurity",
      "computer security", "compiler", "database", "systems programming", "kernel",
      "parallel computing", "cloud computing", "virtualization", "file system",
      "computer architecture", "microarchitecture", "memory management",
      "concurrent", "network protocol", "system design", "storage system",
      "시스템", "운영체제", "보안", "데이터베이스", "분산 시스템"], "systems"),

    (["data mining", "data analysis", "data science", "data-driven", "big data",
      "business intelligence", "data warehouse", "analytics", "visualization",
      "exploratory", "데이터 분석", "데이터 사이언스", "빅데이터"], "data"),

    (["software engineering", "human-computer interaction", "hci", "user interface",
      "user experience", "ux", "usability", "interaction design", "agile",
      "mobile application", "web development", "haptics", "virtual reality",
      "augmented reality", "소프트웨어 공학", "사용자 인터페이스", "햅틱스"], "sw_eng"),

    (["algorithm", "computational complexity", "theory of computation", "automata",
      "formal language", "programming language", "type theory", "formal verification",
      "discrete mathematics", "combinatorics", "graph theory", "logic programming",
      "cryptography", "coding theory", "optimization algorithm",
      "알고리즘", "이론", "암호화", "계산이론"], "theory_cs"),

    (["semiconductor", "vlsi", "chip design", "integrated circuit", "cmos", "transistor",
      "nanofabrication", "lithography", "mosfet", "memory device", "display device",
      "electronic device", "quantum device", "neuromorphic",
      "반도체", "집적회로", "나노소자", "vlsi 설계"], "semiconductor"),

    (["embedded system", "robotics", "robot", "control system", "microcontroller",
      "real-time system", "iot", "internet of things", "automation", "mechatronics",
      "autonomous", "drone", "actuator", "sensor system",
      "로보틱스", "제어", "임베디드", "자율 주행"], "embedded"),

    (["signal processing", "wireless communication", "antenna", "radar",
      "information theory", "channel coding", "modulation", "mimo", "5g", "6g",
      "electromagnetics", "photonics", "optics", "terahertz", "rf circuit",
      "신호처리", "통신", "전자기", "포토닉스"], "signal"),

    (["power electronics", "electric power", "energy system", "smart grid",
      "renewable energy", "battery", "fuel cell", "solar energy",
      "supercapacitor", "energy storage", "power system",
      "전력", "에너지 시스템", "배터리", "연료전지"], "power"),

    (["abstract algebra", "group theory", "ring theory", "field theory", "galois",
      "topology", "manifold", "algebraic geometry", "number theory",
      "algebraic topology", "differential geometry", "real analysis",
      "complex analysis", "functional analysis", "measure theory",
      "ergodic", "symplectic", "arithmetic geometry",
      "대수학", "위상수학", "수론"], "pure_math"),

    (["quantum mechanics", "quantum field theory", "particle physics", "string theory",
      "condensed matter", "superconductivity", "magnetism", "topological material",
      "quantum information", "quantum computing", "quantum optics",
      "plasma physics", "nuclear physics", "statistical mechanics",
      "양자", "입자물리", "응집물질"], "theo_physics"),

    (["numerical analysis", "scientific computing", "finite element", "finite difference",
      "mathematical modeling", "computational fluid", "high performance computing",
      "mathematical data science", "applied mathematics", "mathematical biology",
      "computational mathematics",
      "수치해석", "계산과학", "응용수학"], "comp_sci_math"),

    (["probability", "statistics", "stochastic", "bayesian", "markov chain",
      "statistical learning", "statistical inference", "time series",
      "monte carlo", "random process", "regression", "hypothesis testing",
      "확률", "통계학", "확률론", "베이즈"], "stats_prob"),

    (["molecular biology", "cell biology", "genetics", "genomics", "proteomics",
      "biochemistry", "molecular mechanism", "gene expression", "dna", "rna",
      "protein structure", "enzyme", "metabolomics", "epigenetics",
      "분자생물학", "세포생물학", "유전체학", "단백질"], "mol_cell"),

    (["systems biology", "regulatory network", "gene regulatory", "metabolic network",
      "biological network", "multi-omics", "synthetic biology",
      "시스템 생물학", "합성생물학"], "sys_bio"),

    (["biomedical engineering", "medical imaging", "medical device", "biosensor",
      "diagnostic", "therapeutic", "tissue engineering", "drug delivery",
      "implantable", "wearable health", "ultrasound", "brain-machine interface",
      "의공학", "의료기기", "바이오센서", "조직공학"], "med_eng"),

    (["neuroscience", "brain", "neural circuit", "cognitive", "connectome",
      "neuroimaging", "electrophysiology", "synaptic", "neurodegenerative",
      "뇌과학", "신경과학", "인지과학"], "neuro"),

    (["computational biology", "bioinformatics", "sequence analysis",
      "structural biology", "protein prediction", "drug discovery",
      "phylogenetics", "생물정보학", "계산생물학", "구조생물학"], "comp_bio"),

    (["organic chemistry", "organic synthesis", "catalysis", "medicinal chemistry",
      "natural product", "organocatalysis", "total synthesis",
      "유기화학", "유기합성", "촉매화학"], "organic_chem"),

    (["materials science", "nanomaterial", "nanostructure", "2d material", "graphene",
      "metamaterial", "functional material", "structural material", "thin film",
      "colloidal", "self-assembly", "supramolecular", "metal-organic",
      "신소재", "나노소재", "기능성 소재"], "materials"),

    (["energy material", "solar cell", "photovoltaic", "electrochemical",
      "electrocatalysis", "carbon capture", "co2 reduction", "hydrogen",
      "environmental chemistry", "green chemistry", "sustainable material",
      "에너지 소재", "태양전지", "수소", "환경화학"], "energy_env"),

    (["polymer", "hydrogel", "soft matter", "biomaterial", "biocompatible",
      "colloid", "biofabrication", "고분자", "하이드로젤", "생체소재"], "polymer"),

    (["science policy", "technology policy", "innovation policy", "r&d policy",
      "technology governance", "과학기술정책"], "sci_policy"),

    (["economics", "finance", "econometrics", "financial engineering",
      "market design", "game theory", "fintech", "risk management",
      "경제", "금융", "계량경제학"], "econ_data"),

    (["education", "e-learning", "edtech", "learning analytics",
      "pedagogy", "교육", "교육공학"], "edu_edtech"),

    (["psychology", "behavioral science", "cognitive science", "decision making",
      "behavioral economics", "user behavior", "심리학", "행동과학", "인지"], "psych_behav"),

    (["ethics", "responsible ai", "ai ethics", "fairness", "algorithmic bias",
      "social impact", "science and technology studies",
      "윤리", "공정성"], "ethics_sts"),
]

# ─── FDV profiles per L2 domain ──────────────────────────────────────────────
L2_FDV: dict[str, dict] = {
    "ml_ai": {
        "maslow": {"self_actualization": 0.78, "esteem": 0.65, "belonging": 0.22, "safety": 0.22},
        "riasec": {"R": 0.12, "I": 0.92, "A": 0.30, "S": 0.15, "E": 0.35, "C": 0.72},
        "sdt": {"autonomy": 0.62, "competence": 0.90, "relatedness": 0.20},
        "career_anchors": {"technical": 0.88, "managerial": 0.10, "autonomy": 0.60,
                           "security": 0.22, "entrepreneurial": 0.48, "social": 0.30,
                           "challenge": 0.88, "lifestyle": 0.40},
    },
    "systems": {
        "maslow": {"self_actualization": 0.60, "esteem": 0.55, "belonging": 0.20, "safety": 0.50},
        "riasec": {"R": 0.30, "I": 0.70, "A": 0.10, "S": 0.10, "E": 0.22, "C": 0.88},
        "sdt": {"autonomy": 0.50, "competence": 0.82, "relatedness": 0.15},
        "career_anchors": {"technical": 0.90, "managerial": 0.10, "autonomy": 0.55,
                           "security": 0.45, "entrepreneurial": 0.22, "social": 0.12,
                           "challenge": 0.72, "lifestyle": 0.55},
    },
    "data": {
        "maslow": {"self_actualization": 0.65, "esteem": 0.60, "belonging": 0.28, "safety": 0.40},
        "riasec": {"R": 0.15, "I": 0.80, "A": 0.25, "S": 0.25, "E": 0.40, "C": 0.82},
        "sdt": {"autonomy": 0.55, "competence": 0.80, "relatedness": 0.30},
        "career_anchors": {"technical": 0.78, "managerial": 0.18, "autonomy": 0.52,
                           "security": 0.42, "entrepreneurial": 0.38, "social": 0.35,
                           "challenge": 0.68, "lifestyle": 0.48},
    },
    "sw_eng": {
        "maslow": {"self_actualization": 0.62, "esteem": 0.58, "belonging": 0.45, "safety": 0.42},
        "riasec": {"R": 0.18, "I": 0.60, "A": 0.40, "S": 0.45, "E": 0.35, "C": 0.70},
        "sdt": {"autonomy": 0.60, "competence": 0.72, "relatedness": 0.50},
        "career_anchors": {"technical": 0.70, "managerial": 0.25, "autonomy": 0.60,
                           "security": 0.38, "entrepreneurial": 0.45, "social": 0.50,
                           "challenge": 0.60, "lifestyle": 0.55},
    },
    "theory_cs": {
        "maslow": {"self_actualization": 0.80, "esteem": 0.60, "belonging": 0.15, "safety": 0.30},
        "riasec": {"R": 0.10, "I": 0.95, "A": 0.20, "S": 0.10, "E": 0.15, "C": 0.80},
        "sdt": {"autonomy": 0.65, "competence": 0.92, "relatedness": 0.12},
        "career_anchors": {"technical": 0.88, "managerial": 0.05, "autonomy": 0.70,
                           "security": 0.28, "entrepreneurial": 0.20, "social": 0.15,
                           "challenge": 0.90, "lifestyle": 0.45},
    },
    "semiconductor": {
        "maslow": {"self_actualization": 0.65, "esteem": 0.60, "belonging": 0.25, "safety": 0.50},
        "riasec": {"R": 0.40, "I": 0.80, "A": 0.15, "S": 0.12, "E": 0.30, "C": 0.70},
        "sdt": {"autonomy": 0.45, "competence": 0.88, "relatedness": 0.20},
        "career_anchors": {"technical": 0.92, "managerial": 0.12, "autonomy": 0.42,
                           "security": 0.55, "entrepreneurial": 0.30, "social": 0.15,
                           "challenge": 0.75, "lifestyle": 0.48},
    },
    "embedded": {
        "maslow": {"self_actualization": 0.68, "esteem": 0.60, "belonging": 0.30, "safety": 0.45},
        "riasec": {"R": 0.55, "I": 0.75, "A": 0.25, "S": 0.20, "E": 0.35, "C": 0.60},
        "sdt": {"autonomy": 0.55, "competence": 0.85, "relatedness": 0.25},
        "career_anchors": {"technical": 0.88, "managerial": 0.15, "autonomy": 0.55,
                           "security": 0.42, "entrepreneurial": 0.40, "social": 0.22,
                           "challenge": 0.80, "lifestyle": 0.45},
    },
    "signal": {
        "maslow": {"self_actualization": 0.65, "esteem": 0.58, "belonging": 0.22, "safety": 0.45},
        "riasec": {"R": 0.28, "I": 0.82, "A": 0.18, "S": 0.12, "E": 0.25, "C": 0.72},
        "sdt": {"autonomy": 0.50, "competence": 0.85, "relatedness": 0.18},
        "career_anchors": {"technical": 0.90, "managerial": 0.10, "autonomy": 0.48,
                           "security": 0.50, "entrepreneurial": 0.28, "social": 0.15,
                           "challenge": 0.72, "lifestyle": 0.50},
    },
    "power": {
        "maslow": {"self_actualization": 0.60, "esteem": 0.55, "belonging": 0.30, "safety": 0.55},
        "riasec": {"R": 0.45, "I": 0.72, "A": 0.15, "S": 0.18, "E": 0.28, "C": 0.65},
        "sdt": {"autonomy": 0.45, "competence": 0.82, "relatedness": 0.22},
        "career_anchors": {"technical": 0.85, "managerial": 0.15, "autonomy": 0.42,
                           "security": 0.58, "entrepreneurial": 0.25, "social": 0.28,
                           "challenge": 0.65, "lifestyle": 0.52},
    },
    "pure_math": {
        "maslow": {"self_actualization": 0.88, "esteem": 0.58, "belonging": 0.15, "safety": 0.28},
        "riasec": {"R": 0.05, "I": 0.95, "A": 0.22, "S": 0.08, "E": 0.12, "C": 0.78},
        "sdt": {"autonomy": 0.72, "competence": 0.92, "relatedness": 0.10},
        "career_anchors": {"technical": 0.85, "managerial": 0.05, "autonomy": 0.78,
                           "security": 0.25, "entrepreneurial": 0.15, "social": 0.12,
                           "challenge": 0.92, "lifestyle": 0.45},
    },
    "theo_physics": {
        "maslow": {"self_actualization": 0.85, "esteem": 0.60, "belonging": 0.18, "safety": 0.28},
        "riasec": {"R": 0.15, "I": 0.95, "A": 0.25, "S": 0.10, "E": 0.15, "C": 0.72},
        "sdt": {"autonomy": 0.68, "competence": 0.90, "relatedness": 0.12},
        "career_anchors": {"technical": 0.85, "managerial": 0.05, "autonomy": 0.72,
                           "security": 0.25, "entrepreneurial": 0.18, "social": 0.18,
                           "challenge": 0.90, "lifestyle": 0.42},
    },
    "comp_sci_math": {
        "maslow": {"self_actualization": 0.72, "esteem": 0.60, "belonging": 0.18, "safety": 0.35},
        "riasec": {"R": 0.20, "I": 0.88, "A": 0.18, "S": 0.10, "E": 0.22, "C": 0.80},
        "sdt": {"autonomy": 0.58, "competence": 0.88, "relatedness": 0.15},
        "career_anchors": {"technical": 0.88, "managerial": 0.08, "autonomy": 0.62,
                           "security": 0.35, "entrepreneurial": 0.25, "social": 0.15,
                           "challenge": 0.82, "lifestyle": 0.48},
    },
    "stats_prob": {
        "maslow": {"self_actualization": 0.72, "esteem": 0.58, "belonging": 0.18, "safety": 0.38},
        "riasec": {"R": 0.12, "I": 0.90, "A": 0.18, "S": 0.15, "E": 0.22, "C": 0.85},
        "sdt": {"autonomy": 0.58, "competence": 0.88, "relatedness": 0.15},
        "career_anchors": {"technical": 0.82, "managerial": 0.08, "autonomy": 0.60,
                           "security": 0.32, "entrepreneurial": 0.25, "social": 0.18,
                           "challenge": 0.80, "lifestyle": 0.48},
    },
    "mol_cell": {
        "maslow": {"self_actualization": 0.78, "esteem": 0.60, "belonging": 0.25, "safety": 0.30},
        "riasec": {"R": 0.35, "I": 0.85, "A": 0.20, "S": 0.22, "E": 0.20, "C": 0.55},
        "sdt": {"autonomy": 0.55, "competence": 0.88, "relatedness": 0.22},
        "career_anchors": {"technical": 0.85, "managerial": 0.08, "autonomy": 0.58,
                           "security": 0.28, "entrepreneurial": 0.22, "social": 0.32,
                           "challenge": 0.85, "lifestyle": 0.42},
    },
    "sys_bio": {
        "maslow": {"self_actualization": 0.75, "esteem": 0.60, "belonging": 0.28, "safety": 0.32},
        "riasec": {"R": 0.25, "I": 0.88, "A": 0.22, "S": 0.25, "E": 0.22, "C": 0.65},
        "sdt": {"autonomy": 0.58, "competence": 0.88, "relatedness": 0.25},
        "career_anchors": {"technical": 0.82, "managerial": 0.10, "autonomy": 0.58,
                           "security": 0.28, "entrepreneurial": 0.28, "social": 0.35,
                           "challenge": 0.82, "lifestyle": 0.42},
    },
    "med_eng": {
        "maslow": {"self_actualization": 0.72, "esteem": 0.62, "belonging": 0.42, "safety": 0.38},
        "riasec": {"R": 0.40, "I": 0.78, "A": 0.22, "S": 0.48, "E": 0.28, "C": 0.55},
        "sdt": {"autonomy": 0.50, "competence": 0.82, "relatedness": 0.45},
        "career_anchors": {"technical": 0.80, "managerial": 0.18, "autonomy": 0.50,
                           "security": 0.38, "entrepreneurial": 0.32, "social": 0.55,
                           "challenge": 0.75, "lifestyle": 0.42},
    },
    "neuro": {
        "maslow": {"self_actualization": 0.82, "esteem": 0.62, "belonging": 0.28, "safety": 0.28},
        "riasec": {"R": 0.28, "I": 0.90, "A": 0.25, "S": 0.30, "E": 0.18, "C": 0.55},
        "sdt": {"autonomy": 0.62, "competence": 0.88, "relatedness": 0.28},
        "career_anchors": {"technical": 0.80, "managerial": 0.08, "autonomy": 0.65,
                           "security": 0.25, "entrepreneurial": 0.22, "social": 0.38,
                           "challenge": 0.88, "lifestyle": 0.42},
    },
    "comp_bio": {
        "maslow": {"self_actualization": 0.78, "esteem": 0.62, "belonging": 0.22, "safety": 0.28},
        "riasec": {"R": 0.22, "I": 0.92, "A": 0.22, "S": 0.18, "E": 0.22, "C": 0.68},
        "sdt": {"autonomy": 0.60, "competence": 0.90, "relatedness": 0.18},
        "career_anchors": {"technical": 0.85, "managerial": 0.08, "autonomy": 0.62,
                           "security": 0.25, "entrepreneurial": 0.28, "social": 0.28,
                           "challenge": 0.85, "lifestyle": 0.42},
    },
    "organic_chem": {
        "maslow": {"self_actualization": 0.72, "esteem": 0.58, "belonging": 0.22, "safety": 0.38},
        "riasec": {"R": 0.40, "I": 0.85, "A": 0.22, "S": 0.15, "E": 0.20, "C": 0.60},
        "sdt": {"autonomy": 0.55, "competence": 0.88, "relatedness": 0.18},
        "career_anchors": {"technical": 0.88, "managerial": 0.08, "autonomy": 0.55,
                           "security": 0.35, "entrepreneurial": 0.22, "social": 0.20,
                           "challenge": 0.82, "lifestyle": 0.45},
    },
    "materials": {
        "maslow": {"self_actualization": 0.70, "esteem": 0.60, "belonging": 0.25, "safety": 0.42},
        "riasec": {"R": 0.45, "I": 0.82, "A": 0.20, "S": 0.15, "E": 0.28, "C": 0.62},
        "sdt": {"autonomy": 0.50, "competence": 0.85, "relatedness": 0.20},
        "career_anchors": {"technical": 0.88, "managerial": 0.10, "autonomy": 0.48,
                           "security": 0.45, "entrepreneurial": 0.30, "social": 0.20,
                           "challenge": 0.78, "lifestyle": 0.48},
    },
    "energy_env": {
        "maslow": {"self_actualization": 0.72, "esteem": 0.60, "belonging": 0.38, "safety": 0.42},
        "riasec": {"R": 0.38, "I": 0.80, "A": 0.22, "S": 0.30, "E": 0.30, "C": 0.62},
        "sdt": {"autonomy": 0.52, "competence": 0.82, "relatedness": 0.35},
        "career_anchors": {"technical": 0.82, "managerial": 0.12, "autonomy": 0.50,
                           "security": 0.42, "entrepreneurial": 0.32, "social": 0.45,
                           "challenge": 0.75, "lifestyle": 0.48},
    },
    "polymer": {
        "maslow": {"self_actualization": 0.65, "esteem": 0.55, "belonging": 0.25, "safety": 0.45},
        "riasec": {"R": 0.40, "I": 0.78, "A": 0.18, "S": 0.18, "E": 0.22, "C": 0.62},
        "sdt": {"autonomy": 0.48, "competence": 0.82, "relatedness": 0.22},
        "career_anchors": {"technical": 0.85, "managerial": 0.10, "autonomy": 0.45,
                           "security": 0.48, "entrepreneurial": 0.25, "social": 0.22,
                           "challenge": 0.72, "lifestyle": 0.50},
    },
    "sci_policy": {
        "maslow": {"self_actualization": 0.72, "esteem": 0.65, "belonging": 0.55, "safety": 0.45},
        "riasec": {"R": 0.12, "I": 0.55, "A": 0.35, "S": 0.60, "E": 0.70, "C": 0.48},
        "sdt": {"autonomy": 0.60, "competence": 0.65, "relatedness": 0.65},
        "career_anchors": {"technical": 0.38, "managerial": 0.52, "autonomy": 0.55,
                           "security": 0.42, "entrepreneurial": 0.42, "social": 0.75,
                           "challenge": 0.60, "lifestyle": 0.55},
    },
    "econ_data": {
        "maslow": {"self_actualization": 0.68, "esteem": 0.65, "belonging": 0.30, "safety": 0.50},
        "riasec": {"R": 0.12, "I": 0.80, "A": 0.22, "S": 0.30, "E": 0.62, "C": 0.78},
        "sdt": {"autonomy": 0.58, "competence": 0.78, "relatedness": 0.32},
        "career_anchors": {"technical": 0.65, "managerial": 0.42, "autonomy": 0.58,
                           "security": 0.48, "entrepreneurial": 0.52, "social": 0.40,
                           "challenge": 0.65, "lifestyle": 0.52},
    },
    "edu_edtech": {
        "maslow": {"self_actualization": 0.70, "esteem": 0.60, "belonging": 0.72, "safety": 0.45},
        "riasec": {"R": 0.10, "I": 0.45, "A": 0.48, "S": 0.82, "E": 0.42, "C": 0.42},
        "sdt": {"autonomy": 0.55, "competence": 0.62, "relatedness": 0.78},
        "career_anchors": {"technical": 0.42, "managerial": 0.35, "autonomy": 0.55,
                           "security": 0.45, "entrepreneurial": 0.38, "social": 0.85,
                           "challenge": 0.58, "lifestyle": 0.58},
    },
    "psych_behav": {
        "maslow": {"self_actualization": 0.72, "esteem": 0.60, "belonging": 0.55, "safety": 0.38},
        "riasec": {"R": 0.12, "I": 0.78, "A": 0.35, "S": 0.65, "E": 0.28, "C": 0.55},
        "sdt": {"autonomy": 0.60, "competence": 0.75, "relatedness": 0.60},
        "career_anchors": {"technical": 0.55, "managerial": 0.22, "autonomy": 0.62,
                           "security": 0.35, "entrepreneurial": 0.30, "social": 0.72,
                           "challenge": 0.70, "lifestyle": 0.55},
    },
    "ethics_sts": {
        "maslow": {"self_actualization": 0.75, "esteem": 0.62, "belonging": 0.58, "safety": 0.38},
        "riasec": {"R": 0.08, "I": 0.62, "A": 0.45, "S": 0.72, "E": 0.40, "C": 0.42},
        "sdt": {"autonomy": 0.65, "competence": 0.68, "relatedness": 0.65},
        "career_anchors": {"technical": 0.38, "managerial": 0.28, "autonomy": 0.65,
                           "security": 0.35, "entrepreneurial": 0.35, "social": 0.82,
                           "challenge": 0.72, "lifestyle": 0.58},
    },
}


def text_to_l2(text: str) -> list[str]:
    """Map course/lab text to L2 domain keys via keyword matching."""
    text_lower = text.lower()
    matched: list[str] = []
    seen: set[str] = set()
    for keywords, l2 in KEYWORD_L2:
        if l2 not in seen and any(kw in text_lower for kw in keywords):
            matched.append(l2)
            seen.add(l2)
    return matched or ["theory_cs"]


def avg_fdv(domains: list[str]) -> dict:
    """Average FDV profiles from a list of L2 domains."""
    valid = [d for d in domains if d in L2_FDV]
    if not valid:
        valid = ["theory_cs"]
    sections = {
        "maslow": list(L2_FDV[valid[0]]["maslow"].keys()),
        "riasec": list(L2_FDV[valid[0]]["riasec"].keys()),
        "sdt": list(L2_FDV[valid[0]]["sdt"].keys()),
        "career_anchors": list(L2_FDV[valid[0]]["career_anchors"].keys()),
    }
    result: dict = {}
    for section, keys in sections.items():
        result[section] = {}
        for k in keys:
            vals = [L2_FDV[d][section][k] for d in valid]
            result[section][k] = round(sum(vals) / len(vals), 3)
    return result


# ─── Task 1: Enrich curriculum courses ───────────────────────────────────────

def process_courses() -> int:
    courses_written = 0
    with open(CURRICULUM_SRC, "r", encoding="utf-8") as fin, \
         open(OUT_COURSES, "w", encoding="utf-8") as fout:
        for i, line in enumerate(fin):
            raw = json.loads(line.strip())
            title = raw.get("course_title", "")
            desc = raw.get("description", "")
            combined = f"{title} {desc}"

            l2_domains = text_to_l2(combined)
            fdv_profile = avg_fdv(l2_domains)

            record = {
                "id": f"COURSE_{i:04d}",
                "type": "course",
                "name": title,
                "description": desc,
                "prerequisites": raw.get("prerequisites", []),
                "l2_domains": l2_domains,
                "fdv_profile": fdv_profile,
            }
            fout.write(json.dumps(record, ensure_ascii=False) + "\n")
            courses_written += 1
    return courses_written


# ─── Task 2: Parse labs markdown → structured records ────────────────────────

DEPT_MAP = {
    "수학과":         ("Mathematics",                 ["pure_math", "stats_prob", "comp_sci_math"]),
    "물리학과":        ("Physics",                     ["theo_physics", "comp_sci_math"]),
    "화학과":         ("Chemistry",                   ["organic_chem", "materials", "mol_cell"]),
    "생명과학과":      ("Life Sciences",               ["mol_cell", "sys_bio", "neuro", "comp_bio"]),
    "신소재공학과":    ("Materials Science & Eng.",    ["materials", "energy_env", "semiconductor", "polymer"]),
    "기계공학과":      ("Mechanical Engineering",      ["embedded", "med_eng", "energy_env"]),
    "산업경영공학과":  ("Industrial & Mgmt. Eng.",     ["data", "econ_data", "sw_eng"]),
    "전자전기공학과":  ("Electrical Engineering",      ["semiconductor", "signal", "ml_ai", "embedded"]),
    "컴퓨터공학과":   ("Computer Science & Eng.",      ["ml_ai", "systems", "theory_cs", "sw_eng"]),
    "화학공학과":     ("Chemical Engineering",         ["materials", "energy_env", "polymer", "mol_cell"]),
    "IT융합공학과":   ("IT Convergence Eng.",          ["med_eng", "embedded", "ml_ai", "sw_eng"]),
    "환경공학부":     ("Environmental Engineering",    ["energy_env", "comp_sci_math"]),
    "인공지능대학원": ("AI Graduate School",           ["ml_ai", "data", "theory_cs"]),
    "첨단원자력공학부":("Advanced Nuclear Eng.",       ["theo_physics", "energy_env", "materials"]),
    "반도체대학원":   ("Semiconductor Grad. School",   ["semiconductor", "materials", "ml_ai"]),
    "소셜데이터사이언스전공": ("Social Data Science",  ["data", "psych_behav", "econ_data"]),
    "의과학전공":     ("Medical Science",              ["med_eng", "mol_cell", "comp_bio"]),
    "양자정보과학전공":("Quantum Information Science", ["theo_physics", "semiconductor"]),
}

# Inline lab definitions from the structured markdown
# (research_area, [professors], [extra_keywords_for_l2])
LAB_RECORDS_RAW: list[dict] = [
    # ─── 수학과 ───────────────────────────────────────────────────
    {"dept": "수학과", "name": "Stochastic Analysis", "professors": ["김건우"],
     "keywords": "stochastic partial differential equations stochastic calculus probability"},
    {"dept": "수학과", "name": "Mathematical Biology", "professors": ["김진수"],
     "keywords": "reaction network theory mathematical biology biological modeling"},
    {"dept": "수학과", "name": "Quantum Mathematical Physics", "professors": ["박재석"],
     "keywords": "mathematical foundation quantum field theory"},
    {"dept": "수학과", "name": "Algebraic Geometry", "professors": ["박지훈", "이경석", "Qirui Li"],
     "keywords": "algebraic geometry number theory arithmetic geometry modular forms"},
    {"dept": "수학과", "name": "Ergodic Theory & Dynamical Systems", "professors": ["손영환"],
     "keywords": "ergodic theory dynamical systems"},
    {"dept": "수학과", "name": "Statistical Machine Learning", "professors": ["신선영"],
     "keywords": "machine learning high-dimensional data analysis statistical genomics"},
    {"dept": "수학과", "name": "Symplectic Geometry", "professors": ["오용근", "조철현"],
     "keywords": "symplectic geometry mathematical physics topology"},
    {"dept": "수학과", "name": "Applied PDE & Fluid Mechanics", "professors": ["이동현", "장진우"],
     "keywords": "applied pde fluid mechanics kinetic theory partial differential equations"},
    {"dept": "수학과", "name": "Topology", "professors": ["전보광", "차재춘"],
     "keywords": "topology 3-manifolds geometry"},
    {"dept": "수학과", "name": "Numerical Analysis & Mathematical Data Science", "professors": ["정재훈"],
     "keywords": "numerical analysis scientific computing mathematical data science"},
    {"dept": "수학과", "name": "Number Theory & Cryptography", "professors": ["조성문", "최영주"],
     "keywords": "number theory computational mathematics coding cryptography"},
    {"dept": "수학과", "name": "Applied Numerical Analysis", "professors": ["최민석"],
     "keywords": "numerical analysis applied mathematics"},
    {"dept": "수학과", "name": "Data Science & Applied Mathematics", "professors": ["황형주"],
     "keywords": "data science applied mathematics partial differential equations"},
    {"dept": "수학과", "name": "Representation Theory", "professors": ["Valentin Buciumas"],
     "keywords": "representation theory algebraic combinatorics number theory"},

    # ─── 물리학과 ──────────────────────────────────────────────────
    {"dept": "물리학과", "name": "Condensed Matter Physics", "professors": ["김기석", "김범준", "김준성", "김지훈", "김태환", "박재훈", "서준호", "염한웅", "이길호", "이대수", "이현우", "지승훈", "송창용", "박진수"],
     "keywords": "condensed matter quantum transport surface physics superconductivity magnetism topological material 2d material"},
    {"dept": "물리학과", "name": "Biophysics & Statistical Physics", "professors": ["손민주", "이종봉", "전재형"],
     "keywords": "biophysics statistical physics single molecule cell biophysics nonlinear complex system neuroscience protein dynamics"},
    {"dept": "물리학과", "name": "Quantum Optics & Atomic Physics", "professors": ["김윤호", "김희재", "박경덕", "박지우", "신희득", "이승우", "최영준"],
     "keywords": "quantum optics quantum information atomic physics nanophotonics attosecond femtosecond"},
    {"dept": "물리학과", "name": "Plasma & Accelerator Physics", "professors": ["윤건수", "정모세"],
     "keywords": "plasma physics accelerator nuclear fusion laser"},
    {"dept": "물리학과", "name": "Particle Physics & String Theory", "professors": ["김희철", "박재모"],
     "keywords": "particle physics string theory supersymmetry quantum field theory black hole"},

    # ─── 화학과 ───────────────────────────────────────────────────
    {"dept": "화학과", "name": "Physical Chemistry", "professors": ["김성지", "류순민", "심지훈", "주태하", "김경환"],
     "keywords": "physical chemistry theoretical chemistry computational chemistry spectroscopy surface chemistry"},
    {"dept": "화학과", "name": "Organic & Medicinal Chemistry", "professors": ["이영호", "장영태", "조승환", "지형민", "김현우"],
     "keywords": "organic chemistry organic synthesis catalysis medicinal chemistry chemical biology"},
    {"dept": "화학과", "name": "Inorganic & Materials Chemistry", "professors": ["이인수", "최희철", "서대하"],
     "keywords": "inorganic chemistry materials chemistry supramolecular nanochemistry solid-state"},
    {"dept": "화학과", "name": "Analytical Chemistry", "professors": ["서종철", "최창혁"],
     "keywords": "analytical chemistry biosensor mass spectrometry electrochemistry"},
    {"dept": "화학과", "name": "Polymer & Biochemistry", "professors": ["김원종", "박문정", "박수진", "임현석", "권도훈"],
     "keywords": "polymer biochemistry biosensor protein structure enzyme"},
    {"dept": "화학과", "name": "Biomedical Chemistry", "professors": ["장영태", "임현석", "김원종", "김성지"],
     "keywords": "biomedical chemistry medicinal chemistry molecular imaging drug delivery"},

    # ─── 생명과학과 ────────────────────────────────────────────────
    {"dept": "생명과학과", "name": "Structural Biology & Drug Design", "professors": [],
     "keywords": "structural biology bioinformatics structure-based drug design membrane protein"},
    {"dept": "생명과학과", "name": "Immunology & Molecular Medicine", "professors": [],
     "keywords": "immunology molecular medicine infection"},
    {"dept": "생명과학과", "name": "Systems & Computational Biology", "professors": [],
     "keywords": "systems biology computational biology bioinformatics"},
    {"dept": "생명과학과", "name": "Neuroscience", "professors": [],
     "keywords": "neuroscience neural circuit brain cognitive"},
    {"dept": "생명과학과", "name": "Plant & Cell Biology", "professors": [],
     "keywords": "plant biology cell biology genetics molecular biology"},

    # ─── 신소재공학과 ──────────────────────────────────────────────
    {"dept": "신소재공학과", "name": "Energy Materials", "professors": ["강병우", "권순호", "김용태", "조창순", "천동원"],
     "keywords": "energy technology battery solar fuel cell energy storage materials"},
    {"dept": "신소재공학과", "name": "Electronic & Photonic Materials", "professors": ["강종훈", "김종규", "김종환", "이장식", "조문호", "황현상", "한현"],
     "keywords": "information technology electronic device semiconductor display photonic"},
    {"dept": "신소재공학과", "name": "Healthcare & Biomedical Materials", "professors": ["김연수", "오승수", "이준민", "정성준", "정운룡", "한세광"],
     "keywords": "healthcare technology biomaterial medical device tissue engineering wearable"},
    {"dept": "신소재공학과", "name": "Computational & Structural Materials", "professors": ["이동화", "최시영"],
     "keywords": "computational materials science structural material numerical analysis"},

    # ─── 기계공학과 ────────────────────────────────────────────────
    {"dept": "기계공학과", "name": "Nano/Micro Mechanical Engineering", "professors": ["강대식", "고제성", "김동성", "김석", "김준원", "노준석", "안지환", "임근배"],
     "keywords": "nano micro mechanical engineering nanofabrication metamaterial"},
    {"dept": "기계공학과", "name": "Biomedical Mechanical Engineering", "professors": ["김기현", "김기훈", "김철홍", "박재성", "신동일", "유동현", "장진아", "정완균"],
     "keywords": "biomedical engineering medical imaging ultrasound tissue engineering robotics"},
    {"dept": "기계공학과", "name": "Energy & Mobility Systems", "professors": ["김동식", "김진태", "박형규", "신원동", "조항진", "진현규"],
     "keywords": "energy systems autonomous vehicle electric vehicle propulsion thermodynamics"},

    # ─── 산업경영공학과 ────────────────────────────────────────────
    {"dept": "산업경영공학과", "name": "Business Analytics", "professors": ["고영명", "모상우", "신민석", "이강복", "채민우"],
     "keywords": "applied statistics stochastic simulation optimization deep learning artificial intelligence data science machine learning"},
    {"dept": "산업경영공학과", "name": "Smart Service Systems", "professors": ["김광재", "김덕영", "유희천", "송민석", "조현보", "한성호"],
     "keywords": "smart factory industrial ai quality engineering service systems human factors hci"},
    {"dept": "산업경영공학과", "name": "Risk & Financial Engineering", "professors": ["장봉규", "정광민", "최동구"],
     "keywords": "financial investment risk management financial engineering fintech operations research sustainability"},

    # ─── 전자전기공학과 ────────────────────────────────────────────
    {"dept": "전자전기공학과", "name": "VLSI & Semiconductor Design", "professors": ["강석형", "심재윤"],
     "keywords": "vlsi design automation integrated circuit quantum computing semiconductor chip"},
    {"dept": "전자전기공학과", "name": "AI & Computer Vision (EE)", "professors": ["김광인", "이재호"],
     "keywords": "artificial intelligence computer vision machine learning deep learning"},
    {"dept": "전자전기공학과", "name": "Communications & Signal Processing", "professors": ["양경철", "이남윤", "홍원빈"],
     "keywords": "wireless communication 6g signal processing rf analog electromagnetics"},
    {"dept": "전자전기공학과", "name": "Power & Energy Systems (EE)", "professors": ["김영진"],
     "keywords": "power system carbon neutral energy smart grid"},
    {"dept": "전자전기공학과", "name": "Bioelectronics & Neuroscience (EE)", "professors": ["김형함"],
     "keywords": "bioelectronics brain neuroscience wearable biosensor"},
    {"dept": "전자전기공학과", "name": "Next-Generation Semiconductor Architecture", "professors": ["이병훈"],
     "keywords": "next generation semiconductor architecture chip design"},
    {"dept": "전자전기공학과", "name": "Photonics & Nanophotonics", "professors": ["노준석"],
     "keywords": "photonics nanophotonics optics metamaterial"},
    {"dept": "전자전기공학과", "name": "Control & BMS", "professors": ["김상우"],
     "keywords": "control system image processing battery management real-time"},

    # ─── 컴퓨터공학과 ──────────────────────────────────────────────
    {"dept": "컴퓨터공학과", "name": "Algorithms Lab", "professors": ["안희갑"],
     "keywords": "algorithm computational complexity discrete mathematics"},
    {"dept": "컴퓨터공학과", "name": "AI of Things (AIoT)", "professors": ["서영주"],
     "keywords": "iot internet of things ai embedded system networking"},
    {"dept": "컴퓨터공학과", "name": "Computer Graphics", "professors": ["이승용", "조성현", "백승환"],
     "keywords": "computer graphics rendering visualization 3d"},
    {"dept": "컴퓨터공학과", "name": "Computer Security", "professors": ["김슬배"],
     "keywords": "computer security cybersecurity systems"},
    {"dept": "컴퓨터공학과", "name": "Computer Vision Lab", "professors": ["조민수", "손진희", "곽수하"],
     "keywords": "computer vision deep learning image recognition object detection machine learning"},
    {"dept": "컴퓨터공학과", "name": "Data Intelligence & Systems", "professors": ["유환조", "한욱신"],
     "keywords": "data intelligence database data systems data mining"},
    {"dept": "컴퓨터공학과", "name": "Machine Learning Lab", "professors": ["김동우", "박상돈", "옥정슬"],
     "keywords": "machine learning deep learning reinforcement learning optimization statistical learning"},
    {"dept": "컴퓨터공학과", "name": "Natural Language Processing", "professors": ["김형훈"],
     "keywords": "natural language processing nlp transformer large language model text"},
    {"dept": "컴퓨터공학과", "name": "Parallel Systems & Architecture", "professors": ["김광선"],
     "keywords": "parallel computing computer architecture high performance computing systems"},
    {"dept": "컴퓨터공학과", "name": "Programming Languages & Verification", "professors": ["배경민"],
     "keywords": "programming language formal verification software verification type theory"},
    {"dept": "컴퓨터공학과", "name": "Human-AI Interaction & Visualization", "professors": ["고성안"],
     "keywords": "human-computer interaction ai visualization user interface"},
    {"dept": "컴퓨터공학과", "name": "Interactive ML & Optimization", "professors": ["이남훈", "전광성"],
     "keywords": "interactive machine learning optimization algorithm computational"},
    {"dept": "컴퓨터공학과", "name": "Large-Scale System Platform", "professors": ["전명재"],
     "keywords": "large scale distributed system cloud computing platform"},
    {"dept": "컴퓨터공학과", "name": "Medical AI", "professors": ["박상현"],
     "keywords": "medical artificial intelligence healthcare imaging computational biology"},
    {"dept": "컴퓨터공학과", "name": "Medical Information Processing", "professors": ["김원화", "류일우"],
     "keywords": "medical information processing health informatics computational biology"},

    # ─── 화학공학과 ────────────────────────────────────────────────
    {"dept": "화학공학과", "name": "Electronic & Nanomaterials (ChE)", "professors": ["김영기", "김철주", "노용영", "노준석", "손재성", "정대성", "정우빈"],
     "keywords": "polymer nanomaterial organic electronic device metamaterial photonic semiconductor"},
    {"dept": "화학공학과", "name": "Bioengineering & Synthetic Biology", "professors": ["이상민", "이정욱", "이준구", "정규열", "차형준"],
     "keywords": "synthetic biology metabolic engineering biosensor tissue engineering biomaterial drug delivery"},
    {"dept": "화학공학과", "name": "Energy & Environmental Engineering", "professors": ["김원배", "용기중", "윤용주", "윤창원", "이기라", "이효민"],
     "keywords": "energy material solar photovoltaic hydrogen fuel cell battery electrochemical environmental catalyst"},

    # ─── IT융합공학과 ──────────────────────────────────────────────
    {"dept": "IT융합공학과", "name": "Digital Healthcare & Brain Science", "professors": ["김도형", "김철홍", "김형함", "박성민"],
     "keywords": "neuroscience brain machine interface medical imaging digital healthcare biosensor"},
    {"dept": "IT융합공학과", "name": "IoT, Robotics & Nano Devices", "professors": ["박주홍", "백창기", "유선철"],
     "keywords": "iot smart city nano device robotics autonomous system"},
    {"dept": "IT융합공학과", "name": "Vision, HCI & Haptics", "professors": ["조민수", "최승문"],
     "keywords": "computer vision haptics virtual reality human-computer interaction"},

    # ─── 환경공학부 ────────────────────────────────────────────────
    {"dept": "환경공학부", "name": "Climate & Atmospheric Science", "professors": ["이기택", "감종훈", "민승기"],
     "keywords": "climate change atmospheric science hydrology global modeling co2 environmental"},
    {"dept": "환경공학부", "name": "Environmental Health & Water Treatment", "professors": ["권세윤", "송우철", "이형주", "조강우"],
     "keywords": "risk assessment environmental policy water treatment electrochemical energy conversion pollution"},

    # ─── 인공지능대학원 ────────────────────────────────────────────
    {"dept": "인공지능대학원", "name": "Media AI (Vision, Graphics, NLP)", "professors": ["곽수하", "김광인", "김원화", "김형훈", "이승용", "조민수"],
     "keywords": "computer vision machine learning computer graphics natural language processing deep learning"},
    {"dept": "인공지능대학원", "name": "Data AI (Systems, Cloud, DB)", "professors": ["박은혁", "서영주", "유환조", "전명재", "한욱신"],
     "keywords": "data mining ai system cloud computing database big data"},
    {"dept": "인공지능대학원", "name": "AI Theory (RL, Optimization, Algorithms)", "professors": ["김동우", "박상돈", "안희갑", "옥정슬", "이남훈", "전광성", "황형주"],
     "keywords": "reinforcement learning optimization algorithm computational geometry machine learning theory"},

    # ─── 첨단원자력공학부 ──────────────────────────────────────────
    {"dept": "첨단원자력공학부", "name": "Advanced Nuclear & SMR Systems", "professors": ["염화성", "조중욱", "조항진", "전준구"],
     "keywords": "nuclear energy small modular reactor safety thermal hydraulics accident tolerant fuel"},
    {"dept": "첨단원자력공학부", "name": "Plasma & Nuclear Materials", "professors": ["윤건수", "정모세", "엄우용"],
     "keywords": "plasma physics nuclear fusion accelerator radioactive waste radiation chemistry materials"},

    # ─── 반도체대학원 ──────────────────────────────────────────────
    {"dept": "반도체대학원", "name": "Advanced Semiconductor Devices & Process", "professors": ["강대환", "강석형", "공병돈", "김병섭", "김세영", "이병훈", "이장식", "황현상"],
     "keywords": "semiconductor new materials process emerging memory ai neuromorphic quantum technology vlsi"},

    # ─── 융합대학원: 소셜데이터사이언스 ───────────────────────────
    {"dept": "소셜데이터사이언스전공", "name": "Social Data Science", "professors": ["배영", "서지현", "이근배"],
     "keywords": "social data analysis cognitive psychology natural language processing complex systems statistics"},

    # ─── 융합대학원: 의과학 ────────────────────────────────────────
    {"dept": "의과학전공", "name": "Medical Science (Cancer, Immunity, Metabolism)", "professors": [],
     "keywords": "cancer genomics immunology diabetes metabolic disease cardiovascular biomedical optics"},

    # ─── 융합대학원: 양자정보과학 ─────────────────────────────────
    {"dept": "양자정보과학전공", "name": "Quantum Information Science", "professors": [],
     "keywords": "quantum information quantum computing quantum device quantum optics condensed matter solid state"},
]


def process_labs() -> int:
    records_written = 0
    with open(OUT_LABS, "w", encoding="utf-8") as fout:
        for i, raw in enumerate(LAB_RECORDS_RAW):
            dept_ko = raw["dept"]
            dept_info = DEPT_MAP.get(dept_ko, (dept_ko, []))
            dept_en = dept_info[0]

            keywords_text = raw["keywords"]
            l2_domains = text_to_l2(keywords_text)
            fdv_profile = avg_fdv(l2_domains)

            record = {
                "id": f"LAB_{i:03d}",
                "type": "lab",
                "name": raw["name"],
                "department": dept_ko,
                "department_en": dept_en,
                "professors": raw["professors"],
                "description": raw["keywords"].replace(" ", ", "),
                "l2_domains": l2_domains,
                "fdv_profile": fdv_profile,
            }
            fout.write(json.dumps(record, ensure_ascii=False) + "\n")
            records_written += 1
    return records_written


# ─── Main ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=== POSTECH Data Enrichment Pipeline ===\n")

    print(f"[1/2] Processing curriculum courses: {CURRICULUM_SRC}")
    n_courses = process_courses()
    print(f"      ✅ {n_courses} courses → {OUT_COURSES}\n")

    print(f"[2/2] Processing lab records from inline definitions")
    n_labs = process_labs()
    print(f"      ✅ {n_labs} lab records → {OUT_LABS}\n")

    print(f"=== Done. Totals: {n_courses} courses, {n_labs} labs ===")
