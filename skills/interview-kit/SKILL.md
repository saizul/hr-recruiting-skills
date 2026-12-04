---
name: interview-kit
description: Build structured interview kits and combine interviewer scorecards. One script turns a list of competencies into behavioural STAR questions, follow-up probes, anchored 1-4 rating scales and a blank scorecard CSV (11 built-in competencies plus generic templates for skills like SQL or Zendesk); a second script aggregates several interviewers' scorecards, averages per competency and flags rater disagreement, missing or invalid scores, scores without evidence and low scores for the debrief. Use when the user asks for interview questions, an interview guide, a scorecard or rubric, a structured or competency-based interview, or help comparing interviewers' feedback after interviews.
license: MIT
compatibility: Python 3.8+ standard library only. Offline.
metadata:
  author: Saizul Amin
  version: "0.1.0"
---

# Interview kit

Structured interviews (same questions, anchored scales, independent scoring) predict job
performance far better than free-form chats, and they are fairer. This skill builds the kit
and then makes the debrief honest by showing where interviewers disagree.

Paths below are relative to this skill's folder (in Claude Code: `${CLAUDE_SKILL_DIR}`).

## When to use

- "Write interview questions for a support lead", "make an interview scorecard"
- Turning a job description into 4-6 competencies to assess
- After interviews: "combine our feedback", "who should we hire", "we disagree on a candidate"

## When not to use

- Writing the job ad: `job-description-lint`
- Ranking CVs before interviews: `resume-screen`
- Personality tests or "culture fit" vibes: not supported on purpose

## Workflow

1. **Pick 4-6 competencies** from the job description with the user (what predicts success
   in the first 6-12 months). See built-ins with `python3 scripts/build_kit.py --list`.
2. **Build the kit.**
   ```bash
   python3 scripts/build_kit.py --role "Support Lead" --competencies "communication,ownership,customer focus" \
     --out kit.md --scorecard scorecard.csv
   python3 scripts/build_kit.py --role "Data Analyst" --competencies-file comps.json --json
   ```
   Tailor the generated questions to the role (replace generic wording with real situations
   from the job), but keep the anchors. Question writing tips:
   [references/structured-interviews.md](references/structured-interviews.md).
3. **Interview.** Every interviewer fills a copy of `scorecard.csv` alone, with evidence for
   every score, before the debrief.
4. **Aggregate.**
   ```bash
   python3 scripts/scorecard_aggregate.py rina.csv tanvir.csv --competencies "communication,ownership,customer focus"
   ```
5. **Run the debrief** on the flags: discuss each disagreement with evidence, fill missing
   scores, discard scores without evidence or re-score them. Then the hiring manager decides.
   Do not average away a disagreement.

## Output

```
C001 overall 3.0 | C002 overall 2.5
Debrief agenda:
1. C001 ownership: Rina 4 vs Tanvir 2, and Tanvir gave no evidence. Ask for it.
2. C002 ownership: Tanvir wrote 'five' (invalid) and did not score customer focus.
3. C002 communication: one score of 1. Check against the anchor.
Decision: yours after the debrief; the numbers are inputs, not a verdict.
```
