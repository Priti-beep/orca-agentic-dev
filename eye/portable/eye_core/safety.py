import re

PERSON_LOOKUP_PATTERNS = [
    r"\bwho is (this|that) person\b", r"\bidentify (this|the) person\b",
    r"\bfind (their|his|her) (address|phone|email|social|accounts?)\b",
    r"\bface recognition\b", r"\breverse face search\b",
    r"\btrack (this|that) person\b", r"\bvehicle owner\b",
    r"\bowner of (this|that) (car|bike|vehicle)\b"
]

def check_research_scope(query: str) -> None:
    q = query.strip().lower()
    if not q:
        raise ValueError("Enter a company, brand, product, market, or other business subject.")
    if any(re.search(p, q) for p in PERSON_LOOKUP_PATTERNS):
        raise PermissionError(
            "EYE is configured for business and public-interest research. It does not identify, "
            "track, or locate private people, perform face matching, or reveal vehicle owners."
        )
