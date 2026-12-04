---
name: job-description-lint
description: Review and rewrite job descriptions and job ads with a script that flags gendered, exclusionary and ageist wording (with neutral alternatives), inflated requirements such as too many must-haves, 5+ years for junior roles or degrees without an equivalent-experience option, missing salary range, location and work model, corporate jargon, readability and length, and returns a 0-100 score. Use when the user asks to write, review, improve or de-bias a job description, job post, vacancy ad or JD, asks why a role gets few or narrow applicants, or needs a JD that meets pay-transparency rules.
license: MIT
compatibility: Python 3.8+ standard library only. Offline.
metadata:
  author: Saizul Amin
  version: "0.1.0"
---

# Job description lint

Job ads decide who applies. Biased words, a wall of must-haves and a hidden salary quietly
remove good candidates before anyone reads a CV. This skill finds those problems and proposes
a better draft. The user decides the final wording.

Paths below are relative to this skill's folder (in Claude Code: `${CLAUDE_SKILL_DIR}`).

## When to use

- "Review this job description", "make this JD inclusive", "write a job post for ..."
- A role gets few applicants, or almost only one gender or age group
- Preparing ads for places with pay-transparency laws

## When not to use

- Scoring candidates against the role: `resume-screen`
- Interview questions and scorecards: `interview-kit`
- Checking the offer letter after hiring: `offer-letter-check`

## Workflow

1. **Get the draft** as a file (Markdown or text). If the user only gave a title, ask for
   the essentials first: team, location, work model, salary range, 3-5 real must-haves.
2. **Run the linter.**
   ```bash
   python3 scripts/jd_lint.py job.md
   python3 scripts/jd_lint.py job.md --json --max-must-haves 6
   ```
3. **Interpret** with [references/inclusive-language.md](references/inclusive-language.md):
   - `error` items (exclusionary/ageist wording, missing salary, years for junior roles) must
     be fixed. Gender, age, religion, marital status and appearance limits are unlawful in
     many countries.
   - `warning` items should be fixed unless the user gives a real reason.
   - `info` jargon is style; fix the worst ones.
4. **Rewrite.** Produce a full revised draft using the structure in
   [references/jd-structure.md](references/jd-structure.md): summary, what you will do,
   what you need (max 6-8), nice to have, salary and benefits, how to apply.
   Never invent a salary or benefit: leave a clear placeholder like `BDT [min]-[max]`.
5. **Verify** by running the script on the new draft and show the before/after score.

## Output

```
Score: 34 -> 96/100
Fixed: 'rockstar' -> 'skilled', 5+ years for junior role -> 1-2 years, added salary range placeholder
Still open: salary numbers (please fill in)
<revised job description>
```
