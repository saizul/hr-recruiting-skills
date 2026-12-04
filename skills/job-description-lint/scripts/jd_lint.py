#!/usr/bin/env python3
"""Lint a job description for biased wording, inflated requirements and missing facts.

Checks:
  * gendered, exclusionary and ageist wording, each with a neutral alternative
  * inflated requirements: too many must-haves, high years-of-experience for junior
    titles, degree requirements without "or equivalent experience"
  * missing salary range, location and work model (pay-transparency laws)
  * corporate jargon, readability (Flesch reading ease) and length

Usage: python3 jd_lint.py JOB.md [--json] [--max-must-haves 8]
Exit codes: 0 = no warnings, 1 = findings, 2 = usage error.
Offline, standard library only. Advisory: a person decides the final wording.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

# term regex -> (category, suggestion)
WORDING = {
    # gendered
    r"\b(?:he|him|his)\b": ("gendered", "use 'you' or 'they'"),
    r"\bshe\b|\bher\b": ("gendered", "use 'you' or 'they'"),
    r"\bsalesman\b": ("gendered", "salesperson"),
    r"\bchairman\b": ("gendered", "chair / chairperson"),
    r"\bmanpower\b": ("gendered", "workforce / staffing"),
    r"\bfireman\b": ("gendered", "firefighter"),
    r"\bforeman\b": ("gendered", "supervisor"),
    r"\bguys\b": ("gendered", "team / everyone"),
    r"\bninjas?\b": ("gendered", "expert"),
    r"\brock ?stars?\b": ("gendered", "skilled / high-performing"),
    r"\bgurus?\b": ("gendered", "specialist"),
    r"\baggressive\b": ("gendered", "ambitious / proactive"),
    r"\bdominant\b|\bdominate\b": ("gendered", "lead"),
    r"\bfearless\b": ("gendered", "confident"),
    r"\bkiller instinct\b": ("gendered", "drive"),
    r"\bman the\b": ("gendered", "staff the / run the"),
    r"\bmale candidates?\b|\bfemale candidates?\b|\bmales? only\b|\bfemales? only\b": (
        "exclusionary",
        "remove the gender requirement unless it is a lawful occupational requirement",
    ),
    # ageist
    r"\byoung\b": ("ageist", "remove; describe the work instead"),
    r"\byouthful\b": ("ageist", "energetic / motivated"),
    r"\bdigital native\b": ("ageist", "comfortable with digital tools"),
    r"\brecent (?:graduate|grad)s?\b": ("ageist", "early-career candidates"),
    r"\bfresh blood\b": ("ageist", "new perspectives"),
    r"\bage (?:limit|below|under|between)\b|\bmaximum age\b|\bnot (?:older|more) than \d+ years? old\b": (
        "ageist",
        "remove the age limit unless required by law",
    ),
    r"\baged? (?:under|below) \d{2}\b|\b(?:under|below) the age of \d{2}\b|\b\d{2}\s*-\s*\d{2} years old\b": (
        "ageist",
        "remove the age limit",
    ),
    r"\boverqualified\b": ("ageist", "remove"),
    # exclusionary / ableist / culture
    r"\bnative (?:english|bangla|bengali)? ?speaker\b": ("exclusionary", "fluent in ..."),
    r"\bmother tongue\b": ("exclusionary", "fluent in ..."),
    r"\bculture fit\b": ("exclusionary", "culture add / shares our values"),
    r"\bwork hard,? play hard\b": ("exclusionary", "describe actual hours and benefits"),
    r"\bwork under pressure\b": ("exclusionary", "describe the deadlines honestly"),
    r"\bable[- ]bodied\b": ("exclusionary", "describe the physical task, e.g. lift 10 kg"),
    r"\bmust (?:be able to )?(?:stand|walk)\b": ("exclusionary", "only if essential; mention accommodations"),
    r"\bgood[- ]looking\b|\battractive\b|\bpleasing personality\b|\bsmart appearance\b": (
        "exclusionary",
        "remove appearance requirements",
    ),
    r"\bfair complexion\b|\bheight\s*[:-]?\s*\d": ("exclusionary", "remove physical requirements"),
    r"\bunmarried\b|\bsingle only\b|\bmarital status\b": ("exclusionary", "remove marital status"),
    r"\b(?:muslim|hindu|christian|buddhist) (?:candidates?|only)\b": ("exclusionary", "remove religion"),
    r"\bcrazy\b|\binsane(?:ly)?\b": ("exclusionary", "very / extremely"),
}

JARGON = [
    "synergy",
    "synergies",
    "leverage",
    "paradigm",
    "move the needle",
    "boil the ocean",
    "best-in-class",
    "world-class",
    "hit the ground running",
    "self-starter",
    "wear many hats",
    "fast-paced",
    "dynamic environment",
    "think outside the box",
    "go-getter",
    "results-driven",
    "thought leader",
    "low-hanging fruit",
    "circle back",
    "bandwidth",
]

JUNIOR_RE = re.compile(r"\b(?:junior|jr\.?|entry[- ]level|intern(?:ship)?|graduate|trainee|associate)\b", re.I)
YEARS_RE = re.compile(
    r"(\d{1,2})\s*\+?\s*(?:-\s*\d{1,2}\s*)?(?:years?|yrs?)(?:'|’)?\s+(?:of\s+)?(?:experience|exp)", re.I
)
DEGREE_RE = re.compile(
    r"\b(?:bachelor'?s?|master'?s?|phd|degree|b\.?sc|m\.?sc|bba|mba|b\.?a\.?|graduate degree)\b", re.I
)
EQUIV_RE = re.compile(r"or equivalent|equivalent (?:practical )?experience|or relevant experience", re.I)
SALARY_RE = re.compile(
    r"(?:salary|pay|compensation|ctc|gross)[^\n]{0,60}?(?:\d[\d,.]*\s*(?:k|lakh|lac)?\s*(?:-|–|to)\s*\d)"
    r"|(?:bdt|tk\.?|taka|usd|\$|€|£|inr|₹|৳)\s*[\d,.]+\s*(?:k|lakh|lac)?\s*(?:-|–|to)\s*(?:bdt|tk\.?|\$|€|£|₹|৳)?\s*[\d,.]+",
    re.I,
)
NEGOTIABLE_RE = re.compile(r"\bnegotiable\b|\bcompetitive salary\b|\bas per company policy\b|\bdoe\b", re.I)
LOCATION_RE = re.compile(r"\blocation\b|\bbased in\b|\boffice in\b|\bcity\b|\bdhaka\b|\bchattogram\b|\bremote\b", re.I)
WORKMODEL_RE = re.compile(r"\bremote\b|\bhybrid\b|\bon[- ]?site\b|\bin[- ]office\b|\bwork from (?:home|office)\b", re.I)
MUST_HEAD_RE = re.compile(
    r"^\s*#*\s*(?:requirements?|must[- ]haves?|qualifications?|what you (?:need|bring)|you (?:have|must have)|"
    r"required skills?|minimum qualifications?)\s*:?\s*$",
    re.I,
)
NICE_HEAD_RE = re.compile(r"nice[- ]to[- ]have|preferred|bonus|plus", re.I)
BULLET_RE = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+\S")
HEAD_RE = re.compile(r"^\s*(?:#+\s+\S|[A-Z][A-Za-z /&'-]{2,40}:\s*$)")


def syllables(word: str) -> int:
    w = word.lower().strip(".,;:!?()'\"")
    if not w:
        return 0
    groups = re.findall(r"[aeiouy]+", w)
    n = len(groups)
    if w.endswith("e") and n > 1 and not w.endswith("le"):
        n -= 1
    return max(1, n)


def reading_ease(text: str) -> float:
    plain = re.sub(r"^\s*(?:[-*•#]+|\d+[.)])\s*", "", text, flags=re.M)
    sentences = [s for s in re.split(r"[.!?]+|\n+", plain) if re.search(r"[A-Za-z]", s)]
    words = re.findall(r"[A-Za-z][A-Za-z'-]*", plain)
    if not words or not sentences:
        return 0.0
    syl = sum(syllables(w) for w in words)
    return round(206.835 - 1.015 * (len(words) / len(sentences)) - 84.6 * (syl / len(words)), 1)


def must_have_bullets(lines: list[str]) -> list[str]:
    out: list[str] = []
    active = False
    for line in lines:
        if MUST_HEAD_RE.match(line):
            active = not NICE_HEAD_RE.search(line)
            continue
        if HEAD_RE.match(line) and not BULLET_RE.match(line):
            active = False
            continue
        if active and BULLET_RE.match(line):
            out.append(line.strip())
    return out


def lint(text: str, max_must: int = 8) -> dict:
    findings: list[dict] = []
    lines = text.splitlines()

    def add(severity, category, line, message, fix=""):
        findings.append({"severity": severity, "category": category, "line": line, "message": message, "fix": fix})

    for i, line in enumerate(lines, 1):
        hits = []
        for pattern, (cat, fix) in WORDING.items():
            for m in re.finditer(pattern, line, re.I):
                hits.append((m.start(), -(m.end() - m.start()), m.end(), m.group(0), cat, fix))
        taken: list[tuple[int, int]] = []
        for start, _neg, end, word, cat, fix in sorted(hits):
            if any(start < e and end > s for s, e in taken):
                continue  # overlapping match of a longer phrase already reported
            taken.append((start, end))
            sev = "error" if cat in ("exclusionary", "ageist") else "warning"
            add(sev, cat, i, f"'{word}'", fix)
        low = line.lower()
        for j in JARGON:
            if j in low:
                add("info", "jargon", i, f"'{j}'", "say what the work actually is")

    title = next((ln for ln in lines if ln.strip()), "")
    junior = bool(JUNIOR_RE.search(title)) or bool(re.search(r"\b(?:junior|entry[- ]level)\b", text[:400], re.I))
    for i, line in enumerate(lines, 1):
        for m in YEARS_RE.finditer(line):
            years = int(m.group(1))
            if junior and years > 2:
                add(
                    "error",
                    "requirements",
                    i,
                    f"{years}+ years asked for a junior/entry-level role",
                    "ask for 0-2 years",
                )
            elif years >= 10:
                add("warning", "requirements", i, f"{years}+ years of experience narrows the pool", "describe skills")
        if DEGREE_RE.search(line) and re.search(r"\b(?:required|must|mandatory|minimum)\b", line, re.I):
            if not EQUIV_RE.search(line):
                add(
                    "warning",
                    "requirements",
                    i,
                    "degree required without 'or equivalent experience'",
                    "add 'or equivalent practical experience'",
                )

    must = must_have_bullets(lines)
    if len(must) > max_must:
        add(
            "warning",
            "requirements",
            0,
            f"{len(must)} must-have requirements (max {max_must}); many qualified people, "
            "especially women, apply only if they meet all of them",
            "move extras to 'Nice to have'",
        )

    if not SALARY_RE.search(text):
        msg = "no salary range"
        if NEGOTIABLE_RE.search(text):
            msg += " ('negotiable'/'competitive' is not a range)"
        add(
            "error",
            "missing",
            0,
            msg + "; pay-transparency laws in several US states, the EU (from 2026) and others require one",
            "add a range, e.g. 'BDT 60,000-80,000 per month'",
        )
    if not LOCATION_RE.search(text):
        add("warning", "missing", 0, "no location", "add city/country or 'remote (time zones ...)'")
    if not WORKMODEL_RE.search(text):
        add("warning", "missing", 0, "no work model", "state remote, hybrid (days) or on-site")

    words = len(re.findall(r"\w+", text))
    if words < 150:
        add("warning", "length", 0, f"only {words} words; candidates cannot judge fit", "aim for 300-700 words")
    elif words > 1000:
        add("warning", "length", 0, f"{words} words; long ads lose readers", "aim for 300-700 words")
    ease = reading_ease(text)
    if ease < 30:
        add("warning", "readability", 0, f"reading ease {ease} (hard)", "shorter sentences, plainer words")

    weights = {"error": 8, "warning": 3, "info": 1}
    score = max(0, 100 - sum(weights[f["severity"]] for f in findings))
    counts = {k: sum(1 for f in findings if f["severity"] == k) for k in weights}
    return {
        "score": score,
        "words": words,
        "reading_ease": ease,
        "must_haves": len(must),
        "counts": counts,
        "findings": findings,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Lint a job description for bias, inflated requirements and gaps.")
    p.add_argument("file", help="job description (.md/.txt), or - for stdin")
    p.add_argument("--json", action="store_true", help="print JSON")
    p.add_argument("--max-must-haves", type=int, default=8)
    args = p.parse_args(argv)
    try:
        text = sys.stdin.read() if args.file == "-" else Path(args.file).read_text(encoding="utf-8")
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    res = lint(text, args.max_must_haves)
    if args.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        print(
            f"Score {res['score']}/100  words={res['words']}  reading ease={res['reading_ease']}  "
            f"must-haves={res['must_haves']}"
        )
        for f in res["findings"]:
            where = f"line {f['line']}" if f["line"] else "doc"
            fix = f"  -> {f['fix']}" if f["fix"] else ""
            print(f"[{f['severity'].upper()}] {f['category']} ({where}): {f['message']}{fix}")
    return 1 if any(f["severity"] != "info" for f in res["findings"]) else 0


if __name__ == "__main__":
    sys.exit(main())
