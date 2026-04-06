import re

# ── re-export salary extractor from scraper so main.py can import from here ──
from scraper import extract_salary  # noqa: F401

# --- Include / Exclude keyword sets ---

TECH_INCLUDE = [
    "developer", "engineer", "architect", "programmer", "devops", "devsecops",
    "cloud", "data", "analyst", "scientist", "payments", "payment", "fintech",
    "backend", "frontend", "full stack", "fullstack", "software", "platform",
    "infrastructure", "security", "network", "database", "api", "microservices",
    "kubernetes", "docker", "aws", "azure", "gcp", "ml", "machine learning",
    "ai ", "artificial intelligence", "blockchain", "risk", "compliance tech",
    "automation", "sre", "site reliability", "java", "python", "c++", "c#",
    "golang", "scala", "spark", "hadoop", "kafka", "etl", "bi developer",
    "quant", "algorithmic", "trading tech", "core banking", "swift", "iso 20022",
    "treasury", "lending", "credit tech", "product manager", "scrum", "agile tech",
    "test engineer", "qa engineer", "sdet", "cybersecurity", "information security",
    "penetration", "devsecops", "itil", "itsm", "erp", "crm developer",
    "mobile developer", "ios", "android", "react", "angular", "node", "typescript",
    "technical", "it ", "digital", "innovation", "transformation"
]

NON_TECH_EXCLUDE = [
    "operations manager", "customer service", "call centre", "call center",
    "teller", "branch manager", "relationship manager", "hr ", "human resources",
    "facilities", "janitor", "receptionist", "admin assistant", "office manager",
    "marketing manager", "sales executive", "loan officer", "mortgage advisor",
    "compliance officer", "audit manager", "legal counsel", "paralegal",
    "accountant", "finance controller", "treasurer", "cfo", "purchasing",
    "procurement", "supply chain", "logistics"
]

# --- Category mapping ---

CATEGORIES = {
    "Payments": [
        "payment", "payments", "swift", "iso 20022", "acquiring", "issuing",
        "pos", "card", "merchant", "wallet", "fintech", "remittance", "transaction"
    ],
    "Risk": [
        "risk", "compliance", "fraud", "aml", "kyc", "regtech", "credit risk",
        "market risk", "operational risk", "quantitative", "quant"
    ],
    "Data": [
        "data", "analytics", "bi ", "business intelligence", "etl", "pipeline",
        "spark", "hadoop", "kafka", "sql", "database", "warehouse", "lake",
        "machine learning", "ml", "ai ", "nlp", "scientist"
    ],
    "Cloud": [
        "cloud", "aws", "azure", "gcp", "devops", "kubernetes", "docker",
        "infrastructure", "platform", "site reliability", "sre", "terraform",
        "devsecops", "ci/cd", "microservices"
    ],
}


def _lower(text: str) -> str:
    return (text or "").lower()


def is_tech_role(title: str, snippet: str = "") -> bool:
    """Return True if the role looks like a tech role."""
    combined = _lower(title) + " " + _lower(snippet)
    for kw in NON_TECH_EXCLUDE:
        if kw in combined and not any(tk in combined for tk in TECH_INCLUDE):
            return False
    return any(kw in combined for kw in TECH_INCLUDE)


def filter_jobs(jobs: list[dict]) -> list[dict]:
    """Keep only tech banking/finance roles."""
    return [j for j in jobs if is_tech_role(j.get("title", ""), j.get("snippet", ""))]


def extract_experience(text: str) -> str:
    """Pull experience requirement from free text."""
    patterns = [
        r"(\d+\+?\s*(?:to|-)\s*\d+)\s*years?",
        r"(\d+\+)\s*years?",
        r"(\d+)\s*years?\s*(?:of\s+)?experience",
        r"experience\s*(?:of\s*)?(\d+\+?\s*(?:to|-)?\s*\d*)\s*years?",
        r"minimum\s*(\d+)\s*years?",
        r"at\s*least\s*(\d+)\s*years?",
    ]
    for pat in patterns:
        m = re.search(pat, (text or "").lower())
        if m:
            return m.group(1).strip() + " years"
    return "Not specified"


def categorize_job(text: str) -> str:
    """Return a category label for the job based on title/snippet."""
    lower = _lower(text)
    for category, keywords in CATEGORIES.items():
        if any(kw in lower for kw in keywords):
            return category
    return "Other"