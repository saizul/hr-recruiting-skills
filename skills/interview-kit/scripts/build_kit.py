#!/usr/bin/env python3
"""Build a structured interview kit from a list of competencies.

For each competency: behavioural (STAR) questions, follow-up probes and an anchored 1-4
rating scale. Writes the kit as Markdown and an empty scorecard CSV for each interviewer.

Usage:
  python3 build_kit.py --role "Support Lead" --competencies "communication,ownership,customer focus"
  python3 build_kit.py --role "Support Lead" --competencies-file comps.json --out kit.md --scorecard card.csv
  python3 build_kit.py --list
comps.json: ["communication", {"name": "SQL", "description": "writes correct queries"}]
Exit codes: 0 = ok, 2 = usage error.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from pathlib import Path

PROBES = [
    "What exactly did you do, as opposed to the team?",
    "What was the result, and how did you know?",
    "What would you do differently now?",
]

BANK = {
    "communication": {
        "questions": [
            "Tell me about a time you had to explain something complex to someone without your background.",
            "Describe a time a message you sent was misunderstood. What happened next?",
        ],
        "anchors": [
            "Unclear or one-sided; no adaptation to the listener",
            "Clear when prompted; limited check for understanding",
            "Adapts to the audience, checks understanding, concise",
            "Shapes shared understanding across groups; prevents misunderstandings proactively",
        ],
    },
    "teamwork": {
        "questions": [
            "Tell me about a time you helped a teammate succeed at something that was not your task.",
            "Describe a project where the team disagreed on the approach. What was your role?",
        ],
        "anchors": [
            "Works alone; credits self; little awareness of others",
            "Cooperates when asked",
            "Shares information, supports others, credits the team",
            "Builds collaboration across teams and lifts others' performance",
        ],
    },
    "problem solving": {
        "questions": [
            "Walk me through a hard problem you solved recently. How did you find the cause?",
            "Tell me about a time your first solution did not work.",
        ],
        "anchors": [
            "Jumps to solutions; no clear reasoning",
            "Solves familiar problems with some structure",
            "Breaks problems down, tests assumptions, uses data",
            "Solves ambiguous problems and prevents repeats with lasting fixes",
        ],
    },
    "ownership": {
        "questions": [
            "Tell me about something that went wrong on your watch. What did you do?",
            "Describe a time you took on a problem nobody owned.",
        ],
        "anchors": [
            "Blames others or circumstances",
            "Owns assigned tasks only",
            "Takes responsibility for outcomes, follows through, admits mistakes",
            "Owns outcomes beyond their role and fixes root causes",
        ],
    },
    "leadership": {
        "questions": [
            "Tell me about a time you had to get people to follow a direction they doubted.",
            "Describe how you handled a team member who was underperforming.",
        ],
        "anchors": [
            "Directs without explaining; avoids hard conversations",
            "Leads when given authority; uneven results",
            "Sets clear goals, gives feedback, develops people",
            "Builds strong teams and leaders; handles conflict well under pressure",
        ],
    },
    "adaptability": {
        "questions": [
            "Tell me about a time priorities changed suddenly. How did you respond?",
            "Describe something new you had to learn quickly for work.",
        ],
        "anchors": [
            "Resists change; performance drops",
            "Adjusts slowly with support",
            "Adjusts plans quickly and keeps quality",
            "Helps others through change and finds the opportunity in it",
        ],
    },
    "customer focus": {
        "questions": [
            "Tell me about a time you turned an unhappy customer around.",
            "Describe a time you had to say no to a customer. How did you handle it?",
        ],
        "anchors": [
            "Follows the script; little empathy",
            "Resolves requests politely",
            "Understands the real need, resolves and follows up",
            "Improves processes so the problem stops for all customers",
        ],
    },
    "conflict resolution": {
        "questions": [
            "Tell me about a serious disagreement with a colleague. How was it resolved?",
            "Describe a time you mediated between two people or teams.",
        ],
        "anchors": [
            "Avoids or escalates conflict",
            "Resolves simple disagreements",
            "Addresses conflict early, listens, finds workable agreements",
            "Turns conflict into better decisions and stronger relationships",
        ],
    },
    "time management": {
        "questions": [
            "Tell me about a week when you had more work than time. What did you do?",
            "Describe a deadline you missed or nearly missed.",
        ],
        "anchors": [
            "Misses deadlines without warning",
            "Meets deadlines with reminders",
            "Prioritises, plans, warns early when at risk",
            "Plans for the team and protects focus on what matters most",
        ],
    },
    "learning agility": {
        "questions": [
            "Tell me about feedback that changed how you work.",
            "Describe the last skill you taught yourself. How did you go about it?",
        ],
        "anchors": [
            "Defensive about feedback; little learning shown",
            "Learns when trained",
            "Seeks feedback and applies it quickly",
            "Learns fast in new areas and shares learning with others",
        ],
    },
    "integrity": {
        "questions": [
            "Tell me about a time you were asked to do something you felt was not right.",
            "Describe a mistake you reported even though nobody would have noticed.",
        ],
        "anchors": [
            "Bends rules for convenience",
            "Follows rules when watched",
            "Consistent and honest, raises concerns",
            "Raises hard issues at personal cost and builds a culture of honesty",
        ],
    },
}


def generic(name: str, description: str = "") -> dict:
    what = description or name
    return {
        "questions": [
            f"Tell me about a time you used {name} to deliver a result that mattered. Walk me through it.",
            f"Describe the hardest situation you faced involving {name}. What did you do?",
            f"Show me how you would approach a realistic {name} task for this role (work sample).",
        ],
        "anchors": [
            f"No credible example of {what}",
            f"Basic {what} with guidance",
            f"Independent, effective {what} with clear results",
            f"Expert {what}; teaches others and improves how the team does it",
        ],
    }


def normalise(items) -> list[dict]:
    out, seen = [], set()
    for it in items:
        if isinstance(it, str):
            it = {"name": it}
        name = str(it.get("name", "")).strip()
        if not name or name.lower() in seen:
            continue
        seen.add(name.lower())
        out.append({"name": name, "description": str(it.get("description", "")).strip()})
    return out


def build(role: str, comps: list[dict]) -> list[dict]:
    kit = []
    for c in comps:
        entry = BANK.get(c["name"].lower()) or generic(c["name"], c["description"])
        kit.append({"competency": c["name"], **entry, "probes": PROBES})
    return kit


def to_markdown(role: str, kit: list[dict], minutes: int) -> str:
    per = max(5, minutes // max(1, len(kit)))
    lines = [
        f"# Interview kit: {role}",
        "",
        f"Structured interview, about {minutes} minutes, ~{per} minutes per competency.",
        "Ask every candidate the same questions in the same order. Take notes on what the candidate",
        "did (Situation, Task, Action, Result). Score each competency alone, right after the",
        "interview, before talking to other interviewers.",
        "",
    ]
    for i, k in enumerate(kit, 1):
        lines += [f"## {i}. {k['competency']}", "", "**Questions**", ""]
        lines += [f"- {q}" for q in k["questions"]]
        lines += ["", "**Probes**", ""] + [f"- {p}" for p in k["probes"]]
        lines += ["", "| Score | Anchor |", "| --- | --- |"]
        lines += [f"| {n} | {a} |" for n, a in enumerate(k["anchors"], 1)]
        lines += ["", "Score (1-4): ____  Evidence: ________________________________", ""]
    lines += [
        "## Do not ask",
        "",
        "Age, marriage or family plans, pregnancy, religion, health or disability, nationality,",
        "or anything unrelated to the job. If the candidate raises it, do not record it.",
        "",
    ]
    return "\n".join(lines)


def to_scorecard(kit: list[dict], candidate: str = "", interviewer: str = "") -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["candidate", "interviewer", "competency", "score", "evidence"])
    for k in kit:
        w.writerow([candidate, interviewer, k["competency"], "", ""])
    return buf.getvalue()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Build a structured interview kit with anchored rating scales.")
    p.add_argument("--role", default="Role")
    p.add_argument("--competencies", help="comma-separated competency names")
    p.add_argument("--competencies-file", help="JSON list of names or {name, description}")
    p.add_argument("--minutes", type=int, default=45, help="interview length (default 45)")
    p.add_argument("--out", help="write Markdown kit here (default: stdout)")
    p.add_argument("--scorecard", help="write blank scorecard CSV here")
    p.add_argument("--json", action="store_true", help="print the kit as JSON")
    p.add_argument("--list", action="store_true", help="list built-in competencies")
    args = p.parse_args(argv)
    if args.list:
        print("\n".join(sorted(BANK)))
        return 0
    items: list = []
    try:
        if args.competencies_file:
            items += json.loads(Path(args.competencies_file).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.competencies:
        items += [c.strip() for c in args.competencies.split(",")]
    comps = normalise(items)
    if not comps:
        print("error: give --competencies or --competencies-file", file=sys.stderr)
        return 2
    if len(comps) > 8:
        print(f"warning: {len(comps)} competencies; 4-6 fit a 45-60 minute interview", file=sys.stderr)
    kit = build(args.role, comps)
    if args.scorecard:
        Path(args.scorecard).write_text(to_scorecard(kit), encoding="utf-8")
    if args.json:
        print(json.dumps({"role": args.role, "kit": kit}, indent=2))
        return 0
    md = to_markdown(args.role, kit, args.minutes)
    if args.out:
        Path(args.out).write_text(md, encoding="utf-8")
        print(f"wrote {args.out} ({len(kit)} competencies)")
    else:
        print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
