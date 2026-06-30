from __future__ import annotations

import re
from pathlib import Path

from .models import normalize_path


IDENT_RE = re.compile(r"\b[A-Za-z_][A-Za-z0-9_]*\b")
CALL_RE = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(")
DEFINE_RE = re.compile(r"^\s*#\s*define\s+([A-Za-z_][A-Za-z0-9_]*)")
FUNC_DEF_RE = re.compile(
    r"^\s*(?:static\s+|inline\s+|extern\s+|const\s+|unsigned\s+|signed\s+|struct\s+|enum\s+|union\s+|void\s+|int\s+|char\s+|long\s+|short\s+|size_t\s+|bool\s+|[A-Za-z_][A-Za-z0-9_]*\s+|[*\s])+"
    r"([A-Za-z_][A-Za-z0-9_]*)\s*\([^;]*\)\s*(?:\{|$)"
)

KEYWORDS = {
    "if",
    "for",
    "while",
    "switch",
    "return",
    "sizeof",
    "NULL",
    "true",
    "false",
    "static",
    "const",
    "struct",
    "enum",
    "void",
    "int",
    "char",
    "long",
    "short",
    "unsigned",
    "signed",
    "case",
    "break",
    "continue",
    "goto",
}

SECURITY_TERMS = {
    "cve",
    "overflow",
    "underflow",
    "bounds",
    "bound",
    "oob",
    "null",
    "uaf",
    "use",
    "free",
    "leak",
    "dos",
    "assert",
    "check",
    "validate",
    "sanitize",
    "length",
    "size",
    "range",
    "alloc",
    "malloc",
    "calloc",
    "realloc",
    "memcpy",
    "memmove",
    "memcmp",
    "strcpy",
    "strncpy",
    "snprintf",
    "integer",
    "wrap",
    "race",
    "permission",
    "privilege",
    "auth",
    "invalid",
    "error",
    "fail",
    "failure",
    "safe",
    "unsafe",
    "vulnerab",
}

GUARD_PATTERNS = [
    r"\bif\s*\(",
    r"\bWARN_ON\s*\(",
    r"\bBUG_ON\s*\(",
    r"\bassert\s*\(",
    r"\breturn\s+[-A-Z_a-z0-9]+",
    r"\bgoto\s+[A-Za-z_][A-Za-z0-9_]*",
    r"==\s*NULL",
    r"!=\s*NULL",
    r"!\s*[A-Za-z_][A-Za-z0-9_]*\s*\(",
    r"[<>]=?",
]


def tokenize(text: str) -> set[str]:
    return {token.lower() for token in IDENT_RE.findall(text)}


def extract_identifiers(text: str) -> set[str]:
    return {token for token in IDENT_RE.findall(text) if token not in KEYWORDS and len(token) > 1}


def extract_used_symbols(text: str) -> set[str]:
    calls = {match.group(1) for match in CALL_RE.finditer(text)}
    return (extract_identifiers(text) | calls) - KEYWORDS


def extract_defined_symbols(text: str) -> set[str]:
    defined: set[str] = set()
    for line in text.splitlines():
        code = line[1:] if line[:1] in {"+", "-"} else line
        define_match = DEFINE_RE.search(code)
        if define_match:
            defined.add(define_match.group(1))
            continue
        func_match = FUNC_DEF_RE.search(code)
        if func_match:
            name = func_match.group(1)
            if name not in KEYWORDS:
                defined.add(name)
    return defined


def classify_path(path: str) -> str:
    path = normalize_path(path)
    lower = path.lower()
    parts = set(Path(lower).parts)
    suffix = Path(lower).suffix
    name = Path(lower).name
    if "test" in parts or "tests" in parts or lower.startswith("test/") or "_test" in name:
        return "test"
    if lower.startswith("doc/") or suffix in {".md", ".rst", ".pod", ".txt"} or name in {"readme", "news", "changes"}:
        return "doc"
    if name in {"makefile", "cmakelists.txt"} or lower.startswith("build"):
        return "build"
    if suffix in {".h", ".hpp", ".hh"} or "/include/" in lower or lower.startswith("include/"):
        return "header"
    return "code"


def is_copyright_or_version_only(text: str) -> bool:
    stripped = [line.strip(" +-") for line in text.splitlines() if line.strip(" +-")]
    if not stripped:
        return False
    patterns = ("copyright", "version", "openssl_version", "nginx_version", "date")
    return all(any(pattern in line.lower() for pattern in patterns) for line in stripped)


def score_security(text: str, file_kind: str, context_tokens: set[str]) -> tuple[float, list[str]]:
    lower = text.lower()
    unit_tokens = tokenize(text)
    score = 0.0
    reasons: list[str] = []

    if file_kind in {"code", "header"}:
        score += 2.0
        reasons.append("code-bearing path")
    if file_kind in {"test", "doc", "build"}:
        score -= 2.0
        reasons.append(f"{file_kind} path")
    if is_copyright_or_version_only(text):
        score -= 5.0
        reasons.append("metadata-only update")

    term_hits = sorted((unit_tokens | set(lower.split())) & SECURITY_TERMS)
    if term_hits:
        score += min(3.0, 0.75 * len(term_hits))
        reasons.append("security terms: " + ", ".join(term_hits[:6]))

    overlap = sorted(unit_tokens & context_tokens & SECURITY_TERMS)
    if overlap:
        score += 2.0
        reasons.append("matches security context: " + ", ".join(overlap[:6]))

    for pattern in GUARD_PATTERNS:
        if re.search(pattern, text):
            score += 0.8
            reasons.append("guard/error/bounds pattern")
            break

    if any(op in text for op in ("<=", ">=", "==", "!=", "&&", "||")):
        score += 0.7
        reasons.append("predicate change")
    if re.search(r"\b(size|len|length|count|num|idx|index)\b", lower):
        score += 0.7
        reasons.append("size/length related")
    if re.search(r"\b(err|fail|invalid|return|goto)\b", lower):
        score += 0.7
        reasons.append("error handling related")

    return score, reasons


def score_support(text: str, file_kind: str) -> tuple[float, list[str]]:
    lower = text.lower()
    score = 0.0
    reasons: list[str] = []
    if file_kind == "header":
        score += 2.0
        reasons.append("header/declaration path")
    if re.search(r"^\s*[+-]\s*#\s*include\b", text, re.MULTILINE):
        score += 1.5
        reasons.append("include update")
    if re.search(r"^\s*[+-]\s*#\s*define\b", text, re.MULTILINE):
        score += 1.5
        reasons.append("macro update")
    if FUNC_DEF_RE.search(text.replace("+", "").replace("-", "")):
        score += 1.2
        reasons.append("function declaration or definition")
    if re.search(r"\b(struct|enum|typedef|extern|static)\b", lower):
        score += 0.8
        reasons.append("type/declaration support")
    return score, reasons
