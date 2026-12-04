#!/usr/bin/env python3
"""Score resumes against a role rubric and produce a ranked shortlist with evidence.

Reads .txt, .md and .docx resumes (docx via zipfile, no dependencies). For each resume it
finds must-have and nice-to-have skills (with synonyms), computes total years of experience
from date ranges (overlaps merged), checks location, and quotes the evidence lines.

Blind mode (--blind) redacts name, contact details, links and lines about age, date of birth,
gender, religion, marital status, nationality, family and photos BEFORE scoring, and labels
candidates C001, C002, ... A mapping file is written only if --key-out is given.

This is decision support. It never rejects anyone: missing items are "to verify" and a person
reviews every candidate.

Usage:
  python3 resume_screen.py RUBRIC.json RESUME_OR_DIR [...] [--blind] [--csv out.csv] [--json]
  python3 resume_screen.py --print-rubric
Exit codes: 0 = ok, 2 = usage error.
"""

from __future__ import annotations

import argparse
import csv
import html
import io
import json
import re
import sys
import zipfile
from datetime import date
from pathlib import Path

EXAMPLE_RUBRIC = {
    "role": "Backend Developer",
    "must_have": [
        {"skill": "Python", "synonyms": ["django", "fastapi", "flask"]},
        {"skill": "SQL", "synonyms": ["postgresql", "postgres", "mysql"]},
        {"skill": "REST API", "synonyms": ["rest", "restful", "api design"]},
    ],
    "nice_to_have": [
        {"skill": "Docker", "synonyms": ["containers"]},
        {"skill": "AWS", "synonyms": ["amazon web services", "ec2", "s3"]},
    ],
    "min_years": 3,
    "locations": ["Dhaka", "Remote"],
    "weights": {"must_have": 60, "nice_to_have": 20, "years": 15, "location": 5},
}

MONTHS = {
    m: i + 1
    for i, names in enumerate(
        [
            ("jan", "january"),
            ("feb", "february"),
            ("mar", "march"),
            ("apr", "april"),
            ("may",),
            ("jun", "june"),
            ("jul", "july"),
            ("aug", "august"),
            ("sep", "sept", "september"),
            ("oct", "october"),
            ("nov", "november"),
            ("dec", "december"),
        ]
    )
    for m in names
}
_MON = (
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?"
    r"|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
)
_YEAR = r"(?:19|20)\d{2}"
_POINT = rf"(?:{_MON}\.?\s*,?\s*{_YEAR}|\d{{1,2}}/{_YEAR}|{_YEAR}-\d{{2}}(?!\d)|{_YEAR}(?!\d))"
_END = rf"(?:{_POINT}|present|current|now|till date|to date|ongoing)"
RANGE_RE = re.compile(rf"({_POINT})\s*(?:-|–|—|to|until)\s*({_END})", re.I)

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE_RE = re.compile(r"(?:\+?\d[\d\s().-]{7,}\d)")
URL_RE = re.compile(r"(?:https?://|www\.)\S+|\b(?:linkedin|github|facebook)\.com/\S+", re.I)
SENSITIVE_RE = re.compile(
    r"\b(?:date of birth|d\.?o\.?b|birth ?date|born|age|gender|sex|religion|marital|unmarried|"
    r"nationality|father'?s name|mother'?s name|spouse|husband|wife|blood group|height|weight|photo|nid|"
    r"national id|passport)\b",
    re.I,
)


def read_text(path: Path) -> str:
    if path.suffix.lower() == ".docx":
        with zipfile.ZipFile(path) as z:
            xml = z.read("word/document.xml").decode("utf-8", "replace")
        xml = re.sub(r"</w:p>|<w:br/>|<w:tab/>", "\n", xml)
        return html.unescape(re.sub(r"<[^>]+>", "", xml))
    return path.read_text(encoding="utf-8", errors="replace")


def redact(text: str) -> tuple[str, int]:
    """Return blind text and number of redactions."""
    count = 0
    out = []
    name_done = False
    for line in text.splitlines():
        stripped = line.strip()
        if not name_done and stripped:
            name_done = True
            # The first non-empty line of a resume is almost always the name.
            out.append("[NAME REDACTED]")
            count += 1
            continue
        if SENSITIVE_RE.search(line) and not RANGE_RE.search(line):
            out.append("[PERSONAL DETAIL REDACTED]")
            count += 1
            continue
        new, n1 = EMAIL_RE.subn("[EMAIL]", line)
        new, n2 = URL_RE.subn("[LINK]", new)
        phones = [0]
        dates = [(d.start(), d.end()) for d in RANGE_RE.finditer(new)]

        def _phone(m, phones=phones, dates=dates):
            if any(m.start() < e and m.end() > s for s, e in dates):
                return m.group(0)  # part of a date range such as 03/2019 - 12/2020, not a phone number
            phones[0] += 1
            return "[PHONE]"

        new = PHONE_RE.sub(_phone, new)
        count += n1 + n2 + phones[0]
        out.append(new)
    return "\n".join(out), count


def _point(s: str, end: bool, today: date) -> tuple[int, int] | None:
    s = s.strip().lower().rstrip(".")
    if s in ("present", "current", "now", "till date", "to date", "ongoing"):
        return today.year, today.month
    m = re.match(rf"({_MON})\.?\s*,?\s*(\d{{4}})", s)
    if m:
        return int(m.group(2)), MONTHS[m.group(1)[:3] if m.group(1)[:4] != "sept" else "sep"]
    m = re.match(r"(\d{1,2})/(\d{4})", s)
    if m and 1 <= int(m.group(1)) <= 12:
        return int(m.group(2)), int(m.group(1))
    m = re.match(r"(\d{4})-(\d{2})", s)
    if m and 1 <= int(m.group(2)) <= 12:
        return int(m.group(1)), int(m.group(2))
    m = re.match(r"(\d{4})$", s)
    if m:
        return int(m.group(1)), 12 if end else 1
    return None


def experience_months(text: str, today: date) -> tuple[int, list[str]]:
    """Total months covered by date ranges, overlapping ranges merged."""
    spans = []
    found = []
    for m in RANGE_RE.finditer(text):
        a, b = _point(m.group(1), False, today), _point(m.group(2), True, today)
        if not a or not b:
            continue
        start, end = a[0] * 12 + a[1] - 1, b[0] * 12 + b[1]
        if end <= start or a[0] < 1950 or end > today.year * 12 + today.month:
            continue
        spans.append((start, end))
        found.append(m.group(0))
    spans.sort()
    total, cur = 0, None
    for s, e in spans:
        if cur and s <= cur[1]:
            cur = (cur[0], max(cur[1], e))
        else:
            if cur:
                total += cur[1] - cur[0]
            cur = (s, e)
    if cur:
        total += cur[1] - cur[0]
    return total, found


def _terms(item) -> tuple[str, list[str]]:
    if isinstance(item, str):
        return item, [item]
    return item["skill"], [item["skill"], *item.get("synonyms", [])]


def find_skill(text: str, terms: list[str]) -> str | None:
    for t in terms:
        pat = re.compile(r"(?<![\w+#.])" + re.escape(t) + r"(?![\w+#])", re.I)
        for line in text.splitlines():
            if pat.search(line):
                return line.strip()[:160]
    return None


def score_resume(text: str, rubric: dict, today: date) -> dict:
    w = {**EXAMPLE_RUBRIC["weights"], **rubric.get("weights", {})}
    must, nice, evidence = [], [], {}
    missing = []
    for item in rubric.get("must_have", []):
        name, terms = _terms(item)
        line = find_skill(text, terms)
        if line:
            must.append(name)
            evidence[name] = line
        else:
            missing.append(name)
    for item in rubric.get("nice_to_have", []):
        name, terms = _terms(item)
        line = find_skill(text, terms)
        if line:
            nice.append(name)
            evidence[name] = line
    months, ranges = experience_months(text, today)
    years = round(months / 12, 1)
    min_years = rubric.get("min_years") or 0
    n_must, n_nice = len(rubric.get("must_have", [])), len(rubric.get("nice_to_have", []))
    locs = rubric.get("locations") or []
    loc_hit = next((loc for loc in locs if re.search(r"\b" + re.escape(loc) + r"\b", text, re.I)), None)
    score = 0.0
    score += w["must_have"] * (len(must) / n_must if n_must else 1)
    score += w["nice_to_have"] * (len(nice) / n_nice if n_nice else 1)
    score += w["years"] * (min(1.0, years / min_years) if min_years else 1)
    score += w["location"] * (1 if (loc_hit or not locs) else 0)
    verify = [f"must-have not found: {m}" for m in missing]
    if min_years and years < min_years:
        verify.append(f"dated experience {years}y < {min_years}y (dates may be missing from the resume)")
    if locs and not loc_hit:
        verify.append("location not stated")
    return {
        "score": round(score, 1),
        "must_have": must,
        "missing_must_have": missing,
        "nice_to_have": nice,
        "years": years,
        "date_ranges": ranges,
        "location": loc_hit or "",
        "evidence": evidence,
        "to_verify": verify,
    }


def collect(paths: list[str]) -> list[Path]:
    files: list[Path] = []
    for p in map(Path, paths):
        if p.is_dir():
            files += sorted(f for f in p.iterdir() if f.suffix.lower() in (".txt", ".md", ".docx"))
        elif p.is_file():
            files.append(p)
        else:
            raise FileNotFoundError(str(p))
    return files


def screen(rubric: dict, files: list[Path], blind: bool, today: date) -> list[dict]:
    rows = []
    for i, f in enumerate(files, 1):
        text = read_text(f)
        redactions = 0
        if blind:
            text, redactions = redact(text)
        res = score_resume(text, rubric, today)
        res["candidate"] = f"C{i:03d}" if blind else f.stem
        res["file"] = "" if blind else str(f)
        res["redactions"] = redactions
        rows.append(res)
    rows.sort(key=lambda r: (-r["score"], r["candidate"]))
    for rank, r in enumerate(rows, 1):
        r["rank"] = rank
    return rows


def to_csv(rows: list[dict]) -> str:
    buf = io.StringIO()
    wr = csv.writer(buf)
    wr.writerow(
        [
            "rank",
            "candidate",
            "score",
            "must_have",
            "missing_must_have",
            "nice_to_have",
            "years",
            "location",
            "to_verify",
        ]
    )
    for r in rows:
        wr.writerow(
            [
                r["rank"],
                r["candidate"],
                r["score"],
                "; ".join(r["must_have"]),
                "; ".join(r["missing_must_have"]),
                "; ".join(r["nice_to_have"]),
                r["years"],
                r["location"],
                "; ".join(r["to_verify"]),
            ]
        )
    return buf.getvalue()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Score resumes against a rubric (decision support, never auto-reject).")
    p.add_argument("rubric", nargs="?", help="rubric JSON")
    p.add_argument("resumes", nargs="*", help="resume files or folders (.txt, .md, .docx)")
    p.add_argument("--blind", action="store_true", help="redact identity and protected details before scoring")
    p.add_argument("--csv", help="write ranked shortlist CSV here")
    p.add_argument("--key-out", help="with --blind: write candidate-id to file mapping here (keep private)")
    p.add_argument("--json", action="store_true", help="print JSON")
    p.add_argument("--today", help="YYYY-MM-DD used for 'present' (default: today)")
    p.add_argument("--print-rubric", action="store_true", help="print an example rubric and exit")
    args = p.parse_args(argv)
    if args.print_rubric:
        print(json.dumps(EXAMPLE_RUBRIC, indent=2))
        return 0
    if not args.rubric or not args.resumes:
        p.print_usage(sys.stderr)
        print("error: need RUBRIC.json and at least one resume", file=sys.stderr)
        return 2
    try:
        rubric = json.loads(Path(args.rubric).read_text(encoding="utf-8"))
        files = collect(args.resumes)
        today = date.fromisoformat(args.today) if args.today else date.today()
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if not files:
        print("error: no .txt, .md or .docx resumes found", file=sys.stderr)
        return 2
    try:
        rows = screen(rubric, files, args.blind, today)
    except (KeyError, zipfile.BadZipFile) as exc:
        print(f"error: cannot read resume or rubric: {exc}", file=sys.stderr)
        return 2
    if args.blind and args.key_out:
        mapping = {f"C{i:03d}": str(f) for i, f in enumerate(files, 1)}
        Path(args.key_out).write_text(json.dumps(mapping, indent=2), encoding="utf-8")
    if args.csv:
        Path(args.csv).write_text(to_csv(rows), encoding="utf-8")
    if args.json:
        print(json.dumps({"role": rubric.get("role", ""), "blind": args.blind, "candidates": rows}, indent=2))
    else:
        print(f"Role: {rubric.get('role', '')}  candidates: {len(rows)}  blind: {args.blind}")
        for r in rows:
            print(f"\n#{r['rank']} {r['candidate']}  score {r['score']}  years {r['years']}")
            for skill, line in r["evidence"].items():
                print(f"   + {skill}: {line}")
            for v in r["to_verify"]:
                print(f"   ? {v}")
        print("\nDecision support only: a person reviews every candidate; nobody is rejected by this score.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
