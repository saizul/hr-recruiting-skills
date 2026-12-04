#!/usr/bin/env python3
"""Aggregate interviewers' scorecards and flag disagreement, gaps and weak evidence.

Input: one or more CSV files with columns candidate, interviewer, competency, score, evidence
(the format written by build_kit.py). Scores are 1-4.

Flags:
  * disagreement: scores for the same candidate and competency differ by --spread or more
  * missing: an interviewer scored some competencies for a candidate but not others,
    or a competency from --competencies was not scored by anyone
  * invalid: score not an integer 1-4
  * no evidence: a score without written evidence
  * low score: any 1 (a concern to discuss, not an automatic no)

Usage: python3 scorecard_aggregate.py card1.csv card2.csv [--competencies "a,b"] [--json]
Exit codes: 0 = ok, 1 = flags found, 2 = usage error.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict

REQUIRED = ("candidate", "interviewer", "competency", "score")


def load(paths: list[str]) -> list[dict]:
    rows = []
    for path in paths:
        with open(path, newline="", encoding="utf-8-sig") as fh:
            reader = csv.DictReader(fh)
            cols = [c.strip().lower() for c in (reader.fieldnames or [])]
            missing = [c for c in REQUIRED if c not in cols]
            if missing:
                raise ValueError(f"{path}: missing columns {', '.join(missing)}")
            for raw in reader:
                row = {k.strip().lower(): (v or "").strip() for k, v in raw.items() if k}
                if not row.get("candidate") and not row.get("competency"):
                    continue
                row["source"] = path
                rows.append(row)
    return rows


def aggregate(rows: list[dict], expected: list[str] | None = None, spread: int = 2) -> dict:
    flags: list[dict] = []
    scores = defaultdict(lambda: defaultdict(dict))  # cand -> comp -> interviewer -> score
    comps_by_cand = defaultdict(set)
    interviewers = defaultdict(set)
    seen = set()
    for r in rows:
        cand, who, comp = r["candidate"], r["interviewer"], r["competency"]
        seen.add((cand, who, comp))
        comps_by_cand[cand].add(comp)
        interviewers[cand].add(who)
        s = r.get("score", "")
        if s == "":
            flags.append({"type": "missing", "candidate": cand, "competency": comp, "detail": f"{who} left it blank"})
            continue
        try:
            val = int(float(s))
            if float(s) != val or not 1 <= val <= 4:
                raise ValueError
        except ValueError:
            flags.append({"type": "invalid", "candidate": cand, "competency": comp, "detail": f"{who}: '{s}'"})
            continue
        scores[cand][comp][who] = val
        if not r.get("evidence"):
            flags.append(
                {"type": "no evidence", "candidate": cand, "competency": comp, "detail": f"{who} scored {val}"}
            )
        if val == 1:
            flags.append({"type": "low score", "candidate": cand, "competency": comp, "detail": f"{who} gave 1"})

    summary = {}
    for cand in sorted(comps_by_cand):
        comps = sorted(comps_by_cand[cand] | set(expected or []))
        per = {}
        for comp in comps:
            got = scores[cand].get(comp, {})
            for who in sorted(interviewers[cand]):
                if (cand, who, comp) not in seen:
                    flags.append(
                        {"type": "missing", "candidate": cand, "competency": comp, "detail": f"{who} did not score"}
                    )
            if not got:
                per[comp] = {"mean": None, "min": None, "max": None, "n": 0}
                continue
            vals = list(got.values())
            per[comp] = {
                "mean": round(sum(vals) / len(vals), 2),
                "min": min(vals),
                "max": max(vals),
                "n": len(vals),
                "by": got,
            }
            if len(vals) > 1 and max(vals) - min(vals) >= spread:
                flags.append(
                    {
                        "type": "disagreement",
                        "candidate": cand,
                        "competency": comp,
                        "detail": ", ".join(f"{k}={v}" for k, v in sorted(got.items())),
                    }
                )
        means = [v["mean"] for v in per.values() if v["mean"] is not None]
        summary[cand] = {
            "overall": round(sum(means) / len(means), 2) if means else None,
            "interviewers": sorted(interviewers[cand]),
            "competencies": per,
        }
    order = {"invalid": 0, "missing": 1, "disagreement": 2, "low score": 3, "no evidence": 4}
    flags.sort(key=lambda f: (f["candidate"], order[f["type"]], f["competency"]))
    return {"candidates": summary, "flags": flags}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Aggregate interview scorecards and flag disagreement and gaps.")
    p.add_argument("files", nargs="+", help="scorecard CSV files")
    p.add_argument("--competencies", help="comma-separated competencies every candidate must be scored on")
    p.add_argument("--spread", type=int, default=2, help="score gap that counts as disagreement (default 2)")
    p.add_argument("--json", action="store_true", help="print JSON")
    args = p.parse_args(argv)
    expected = [c.strip() for c in args.competencies.split(",") if c.strip()] if args.competencies else None
    try:
        rows = load(args.files)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    res = aggregate(rows, expected, args.spread)
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        for cand, s in res["candidates"].items():
            print(f"{cand}: overall {s['overall']}  interviewers: {', '.join(s['interviewers'])}")
            for comp, v in s["competencies"].items():
                rng = f"{v['min']}-{v['max']}" if v["n"] else "-"
                print(f"   {comp:<24} mean {v['mean']}  range {rng}  n={v['n']}")
        if res["flags"]:
            print("\nFlags (discuss in the debrief):")
            for f in res["flags"]:
                print(f"  [{f['type']}] {f['candidate']} / {f['competency']}: {f['detail']}")
    return 1 if res["flags"] else 0


if __name__ == "__main__":
    sys.exit(main())
