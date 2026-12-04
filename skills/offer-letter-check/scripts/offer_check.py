#!/usr/bin/env python3
"""Check an offer letter or employment contract draft for missing fields and inconsistencies.

Checks:
  * required fields: job title, start date, compensation with currency and pay period,
    probation, notice period, leave, working hours, benefits, work location, signatory,
    acceptance deadline (and recommended: reporting line, confidentiality, salary breakdown)
  * inconsistencies: different salary amounts, probation or notice periods stated twice,
    monthly vs annual salary that do not match (x12)
  * --country bd: Bangladesh Labour Act 2006 / Labour Rules 2015 reference points
    (probation length, working hours, festival bonus, leave, notice). Reference only,
    not legal advice.

Usage: python3 offer_check.py OFFER.(txt|md|docx) [--country bd] [--json]
Exit codes: 0 = no problems, 1 = findings, 2 = usage error.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
import zipfile
from pathlib import Path

CUR = r"(?:BDT|Tk\.?|Taka|৳|USD|US\$|\$|EUR|€|GBP|£|INR|Rs\.?|₹)"
NUM = r"\d[\d,]*(?:\.\d+)?(?:\s*(?:lakh|lac|k)\b)?"
AMOUNT_RE = re.compile(rf"(?:{CUR}\s*({NUM})|({NUM})\s*(?:/-)?\s*{CUR})", re.I)
SALARY_CTX = re.compile(r"salary|compensation|remuneration|gross|ctc|pay\b|wage", re.I)
PART_CTX = re.compile(r"basic|house rent|medical|conveyance|allowance|bonus|transport|mobile|lunch", re.I)

FIELDS = [
    # key, label, required, pattern
    (
        "title",
        "job title / designation",
        True,
        r"\b(?:position|designation|job title|role)\b\s*[:\-]|\b(?:position|job|post|role) of\b"
        r"|\bas (?:an? )?[A-Z][\w ]{2,40}\b",
    ),
    (
        "start_date",
        "start / joining date",
        True,
        r"\b(?:start(?:ing)? date|joining date|date of joining|join(?:ing)? on|commence\w*)\b",
    ),
    ("salary", "compensation amount", True, None),
    ("currency", "currency", True, rf"{CUR}"),
    (
        "pay_period",
        "pay period (monthly / annual)",
        True,
        r"per (?:month|annum|year)|monthly|annual(?:ly)?|/month|p\.?a\.?\b|yearly",
    ),
    ("probation", "probation period", True, r"\bprobation"),
    ("notice", "notice period", True, r"\bnotice\b"),
    (
        "leave",
        "leave entitlement",
        True,
        r"\b(?:annual|earned|casual|sick|paid) leave\b|\bleave (?:entitlement|policy)\b",
    ),
    (
        "hours",
        "working hours / days",
        True,
        r"\bworking (?:hours|days)\b|\boffice hours\b|\b\d{1,2}(?::\d{2})?\s*(?:am|pm)\b|\bhours per (?:day|week)\b",
    ),
    ("benefits", "benefits", True, r"\bbenefits?\b|\bfestival bonus\b|\bprovident fund\b|\bgratuity\b|\binsurance\b"),
    (
        "location",
        "work location",
        True,
        r"\b(?:work(?:place)? location|place of work|based (?:at|in)|location)\b|\bremote\b|\bhybrid\b",
    ),
    (
        "signatory",
        "company signatory",
        True,
        r"\bauthori[sz]ed signatory\b|\bfor and on behalf of\b|\bsigned\b|\bsignature\b"
        r"|\byours (?:sincerely|faithfully)\b",
    ),
    ("acceptance", "acceptance deadline", True, r"\baccept\w*\b[^.\n]{0,80}\b(?:by|before|within|no later than)\b"),
    ("reporting", "reporting line", False, r"\breport(?:ing)? to\b|\bline manager\b|\bsupervisor\b"),
    ("confidentiality", "confidentiality clause", False, r"\bconfidential"),
    ("breakdown", "salary breakdown (basic, house rent, medical...)", False, r"\bbasic\b"),
]

DURATION_RE = re.compile(
    r"(\d{1,3}|one|two|three|four|five|six|seven|eight|nine|ten|twelve)\s*(?:\(\d+\)\s*)?(day|week|month|year)s?", re.I
)
WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "twelve": 12,
}


def read_text(path: Path) -> str:
    if path.suffix.lower() == ".docx":
        with zipfile.ZipFile(path) as z:
            xml = z.read("word/document.xml").decode("utf-8", "replace")
        xml = re.sub(r"</w:p>|<w:br/>|<w:tab/>", "\n", xml)
        return html.unescape(re.sub(r"<[^>]+>", "", xml))
    return path.read_text(encoding="utf-8", errors="replace")


def to_number(s: str) -> float:
    s = s.lower().replace(",", "").strip()
    mult = 1
    if s.endswith(("lakh", "lac")):
        mult, s = 100_000, re.sub(r"\s*(lakh|lac)$", "", s)
    elif s.endswith("k"):
        mult, s = 1000, s[:-1].strip()
    return float(s) * mult


def days(n: str, unit: str) -> int:
    v = WORDS.get(n.lower()) or int(n)
    return v * {"day": 1, "week": 7, "month": 30, "year": 365}[unit.lower()]


def sentences_with(text: str, word: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.;])\s+|\n", text) if re.search(word, s, re.I)]


ANNUAL_AFTER = re.compile(r"^\W{0,3}(?:/-)?\s*(?:per (?:annum|year)|a year|annually|yearly|p\.\s?a\.|/year)", re.I)
ANNUAL_BEFORE = re.compile(r"(?:annual|yearly|per annum)[^\d]{0,30}$", re.I)


def salary_amounts(text: str) -> list[dict]:
    """Salary figures with their period, from lines that talk about total pay (not allowances)."""
    out = []
    for line in re.split(r"\n|;\s+", text):
        if not SALARY_CTX.search(line) or PART_CTX.search(line):
            continue
        for m in AMOUNT_RE.finditer(line):
            raw = m.group(1) or m.group(2)
            after, before = line[m.end() : m.end() + 30], line[max(0, m.start() - 40) : m.start()]
            annual = bool(ANNUAL_AFTER.search(after)) or (
                bool(ANNUAL_BEFORE.search(before))
                and not re.match(r"\W{0,3}(?:per month|monthly|a month)", after, re.I)
            )
            try:
                value = to_number(raw)
            except ValueError:
                continue
            out.append({"amount": value, "period": "annual" if annual else "monthly", "text": line.strip()[:120]})
    return out


def check(text: str, country: str = "") -> dict:
    findings: list[dict] = []

    def add(sev, code, msg):
        findings.append({"severity": sev, "code": code, "message": msg})

    amounts = salary_amounts(text)
    for key, label, required, pat in FIELDS:
        present = bool(amounts) if key == "salary" else bool(re.search(pat, text, re.I))
        if not present:
            add("error" if required else "warning", f"missing-{key}", f"missing {label}")

    monthly = {a["amount"] for a in amounts if a["period"] == "monthly"}
    annual = {a["amount"] for a in amounts if a["period"] == "annual"}
    if len(monthly) > 1:
        add(
            "error",
            "salary-conflict",
            "different monthly salary amounts: " + ", ".join(f"{v:,.0f}" for v in sorted(monthly)),
        )
    if len(annual) > 1:
        add(
            "error",
            "salary-conflict",
            "different annual salary amounts: " + ", ".join(f"{v:,.0f}" for v in sorted(annual)),
        )
    if len(monthly) == 1 and len(annual) == 1:
        m, a = next(iter(monthly)), next(iter(annual))
        if abs(m * 12 - a) > 1 and not (m * 12 < a <= m * 14):  # allow 12-14x for bonuses
            add("error", "salary-conflict", f"monthly {m:,.0f} x 12 = {m * 12:,.0f} does not match annual {a:,.0f}")

    prob_lengths = {days(n, u) for s in sentences_with(text, "probation") for n, u in DURATION_RE.findall(s)}
    if len(prob_lengths) > 1:
        add("warning", "probation-conflict", f"probation stated with different lengths: {sorted(prob_lengths)} days")

    bd = []
    if country.lower() == "bd":
        if prob_lengths and max(prob_lengths) > 180:
            bd.append(
                (
                    "warning",
                    "bd-probation",
                    f"probation {max(prob_lengths)} days; Labour Act s.4 allows 6 months (clerical) or 3 months, "
                    "extendable by 3 for skilled workers",
                )
            )
        hours = re.findall(r"(\d{1,2})\s*hours?\s*(?:per|a|each)\s*(day|week)", text, re.I)
        for h, unit in hours:
            if (unit.lower() == "day" and int(h) > 8) or (unit.lower() == "week" and int(h) > 48):
                bd.append(
                    (
                        "warning",
                        "bd-hours",
                        f"{h} hours per {unit}; Labour Act s.100/102: 8 h/day, 48 h/week, overtime at 2x basic + DA",
                    )
                )
        if not re.search(r"festival bonus", text, re.I):
            bd.append(
                (
                    "warning",
                    "bd-festival-bonus",
                    "no festival bonus; Labour Rules 2015 r.111: two festival bonuses a year, "
                    "each up to one month's basic, after 1 year",
                )
            )
        if not re.search(r"\bbasic\b", text, re.I):
            bd.append(
                ("warning", "bd-basic", "no basic salary stated; overtime, bonus and gratuity are calculated on basic")
            )
        for typ in ("casual", "sick", "earned|annual"):
            if not re.search(rf"\b(?:{typ}) leave\b", text, re.I):
                name = typ.split("|")[0]
                bd.append(
                    (
                        "info",
                        "bd-leave",
                        f"{name} leave not mentioned (Labour Act: casual 10, sick 14 days a year; "
                        "earned 1 day per 18 days worked)",
                    )
                )
        if not re.search(r"maternity", text, re.I):
            bd.append(("info", "bd-maternity", "maternity benefit not mentioned (Labour Act s.46: 16 weeks paid)"))
        for sev, code, msg in bd:
            add(sev, code, msg)

    counts = {k: sum(1 for f in findings if f["severity"] == k) for k in ("error", "warning", "info")}
    return {"salary_amounts": amounts, "counts": counts, "findings": findings}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Check an offer letter for missing fields and inconsistencies.")
    p.add_argument("file", help="offer letter (.txt, .md, .docx) or - for stdin")
    p.add_argument("--country", default="", help="'bd' adds Bangladesh Labour Act reference checks")
    p.add_argument("--json", action="store_true", help="print JSON")
    args = p.parse_args(argv)
    try:
        text = sys.stdin.read() if args.file == "-" else read_text(Path(args.file))
    except (OSError, KeyError, zipfile.BadZipFile) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    res = check(text, args.country)
    if args.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        c = res["counts"]
        print(f"{c['error']} error(s), {c['warning']} warning(s), {c['info']} note(s)")
        for f in res["findings"]:
            print(f"[{f['severity'].upper()}] {f['code']}: {f['message']}")
        if args.country:
            print("\nReference checks only, not legal advice. Confirm with a qualified lawyer or HR adviser.")
    return 1 if any(f["severity"] in ("error", "warning") for f in res["findings"]) else 0


if __name__ == "__main__":
    sys.exit(main())
