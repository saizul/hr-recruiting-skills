---
name: resume-screen
description: Screen resumes and CVs (.txt, .md, .docx) against a role rubric with a script that matches must-have and nice-to-have skills with synonyms, computes years of experience from date ranges with overlaps merged, checks location, quotes the evidence line for every match and writes a ranked shortlist CSV. A blind mode redacts name, contacts, links, age, date of birth, gender, religion, marital status, nationality and family details before scoring. Use when the user asks to shortlist, rank, screen or compare candidates, CVs or resumes for a job, build a screening rubric, or wants a fairer, bias-reduced first pass. Decision support only, never automatic rejection.
license: MIT
compatibility: Python 3.8+ standard library only. Offline; resumes never leave the machine.
metadata:
  author: Saizul Amin
  version: "0.1.0"
---

# Resume screen

A consistent first pass over many CVs: the same rubric for everyone, evidence quoted for every
point, protected details hidden. It ranks and explains; **a person makes every decision**.

Paths below are relative to this skill's folder (in Claude Code: `${CLAUDE_SKILL_DIR}`).

## When to use

- "Shortlist these 40 CVs for the backend role", "rank these resumes"
- Building a screening rubric from a job description
- A team wants blind screening to reduce bias

## When not to use

- Writing or fixing the job ad: `job-description-lint`
- Interview questions and scorecards: `interview-kit`
- Background checks, social media screening or predicting personality: do not do these

## Rules (non-negotiable)

- Never auto-reject. Missing items are listed as "to verify", because CVs omit things and
  keyword matching misses synonyms. Every candidate stays visible to a human reviewer.
- Never score or comment on age, gender, religion, ethnicity, marital status, disability,
  photos, family or nationality, even when not in blind mode.
- Do not paste full CVs or contact details back into chat. Quote the evidence line only.
- Laws such as the EU AI Act (recruitment is high-risk), NYC Local Law 144 and GDPR may require
  notice to candidates, human oversight and bias audits. Remind the user if they plan to use
  this at scale. See [references/fair-screening.md](references/fair-screening.md).

## Workflow

1. **Build the rubric** from the job description with the user: at most 3-6 must-haves, each
   with synonyms; nice-to-haves; minimum years; accepted locations.
   ```bash
   python3 scripts/resume_screen.py --print-rubric > rubric.json
   ```
   Rubric format and weighting: [references/rubric-guide.md](references/rubric-guide.md).
2. **Run the screen**, blind by default:
   ```bash
   python3 scripts/resume_screen.py rubric.json cvs/ --blind --csv shortlist.csv --key-out key.json
   python3 scripts/resume_screen.py rubric.json cvs/ --blind --json
   ```
   PDF CVs: convert first (`pdftotext cv.pdf cv.txt`) or export to .docx.
3. **Review** the ranked list with the user. For each candidate show score, matched items
   with evidence, and the "to verify" list. Treat scores within ~10 points as equal.
4. **Check the rubric, not just the people.** If strong-looking CVs score low, add missing
   synonyms or relax a must-have, then re-run.
5. **Hand over.** The user picks who to interview. Only then use `key.json` to re-identify.

## Output

```
Shortlist for Backend Developer (blind, 3 CVs)
1. C001  90  Python, SQL, REST API (+Docker), 7.8 y, Dhaka
2. C003  90  Python, SQL, REST API (+AWS), 6.0 y, Remote
3. C002  45  REST API (+AWS), 3.6 y  -- verify: Python, SQL, location
Recommendation: interview C001 and C003; ask C002 about backend work before deciding.
CSV: shortlist.csv. Your decision; scores are a guide only.
```
