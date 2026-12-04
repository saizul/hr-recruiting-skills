---
name: offer-letter-check
description: Check job offer letters, appointment letters and employment contract drafts (.txt, .md, .docx) with a script that finds missing required fields (job title, start date, salary amount with currency and pay period, probation, notice period, leave, working hours, benefits, work location, signatory, acceptance deadline), inconsistent salary or probation figures, and monthly vs annual pay that do not add up. An optional Bangladesh mode compares the draft with common Bangladesh Labour Act 2006 and Labour Rules 2015 points such as probation length, 8-hour day, festival bonus, basic salary and leave, as a reference checklist and not legal advice. Use when the user asks to review, proofread, draft or fix an offer letter, appointment letter or employment contract.
license: MIT
compatibility: Python 3.8+ standard library only. Offline.
metadata:
  author: Saizul Amin
  version: "0.1.0"
---

# Offer letter check

An offer letter with two different salaries or no notice period causes disputes later. This
skill catches gaps and contradictions before the letter is sent. It is a checklist, **not legal
advice**: the company confirms terms with a qualified lawyer or HR adviser.

Paths below are relative to this skill's folder (in Claude Code: `${CLAUDE_SKILL_DIR}`).

## When to use

- "Check this offer letter", "is anything missing from this appointment letter?"
- Drafting an offer from agreed terms
- Bangladeshi employers checking letters against common Labour Act points

## When not to use

- The job ad: `job-description-lint`
- Negotiating salary for the candidate or judging if pay is fair: give general info only
- Final legal review of a contract: a lawyer

## Workflow

1. **Get the draft** (.txt, .md or .docx) and ask which country's law applies and whether the
   role is a "worker" under the Bangladesh Labour Act (managerial and administrative staff
   are often outside parts of it).
2. **Run the check.**
   ```bash
   python3 scripts/offer_check.py offer.docx
   python3 scripts/offer_check.py offer.docx --country bd --json
   ```
3. **Interpret.**
   - `error`: missing essentials and conflicting salary figures. Fix before sending.
   - `warning`: recommended clauses and Bangladesh reference points. Explain, let the user decide.
   - `info`: reminders.
   Details and section numbers: [references/bd-labour-act-checklist.md](references/bd-labour-act-checklist.md);
   general structure: [references/offer-letter-fields.md](references/offer-letter-fields.md).
4. **Propose edits** as exact replacement text. Never invent salary, dates or benefits: use
   placeholders like `[joining date]` and ask the user.
5. **Verify** by re-running the script on the revised draft.

## Output

```
Before: 9 errors, 8 warnings. After: 0 errors, 1 warning (probation 6 months: confirm role is clerical).
Fixed: one gross salary (BDT 45,000/month = 540,000/year), notice 60 days, festival bonus clause, signatory block.
Not legal advice; have HR or a lawyer confirm.
```
