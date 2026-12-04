# AGENTS.md

Guidance for Codex CLI and other coding agents that use or work on this repository.

## Using the skills

The skills live in `skills/<name>/SKILL.md` and follow the Agent Skills format.

1. Pick the skill whose `description` matches the user's request:

   | Request is about | Skill |
   | --- | --- |
   | writing, reviewing or de-biasing a job description or job ad | `job-description-lint` |
   | shortlisting, ranking or blind-screening CVs and resumes | `resume-screen` |
   | interview questions, scorecards, combining interviewer feedback | `interview-kit` |
   | offer letters, appointment letters, employment contract drafts | `offer-letter-check` |

2. Read that `SKILL.md` completely and follow its Workflow section in order.
3. Paths such as `scripts/x.py` and `references/y.md` are relative to the skill folder.
   `${CLAUDE_SKILL_DIR}` in the text means that folder.

## Safety rules (apply to every skill)

- Decision support only. Never reject, hire or rank a person as a final decision; a human decides.
- Never score, infer or comment on age, gender, religion, ethnicity, caste, marital status,
  pregnancy, disability, health, nationality or appearance.
- Do not paste full CVs, contact details or salaries of named people back into chat. Quote
  only the evidence line or field needed.
- Scripts are offline and read-only. Never email candidates or post jobs yourself.
- Legal references (Bangladesh Labour Act, EU AI Act, pay-transparency laws) are checklists,
  not legal advice. Say so.

## Working on this repository

```bash
pip install -r requirements-dev.txt
python tools/validate_skills.py
ruff check . && ruff format --check .
pytest
```

- Scripts: Python 3.8+ standard library only, `#!/usr/bin/env python3`, `argparse` with
  `--help`, `--json` for structured output, exit 0/1/2 (ok / findings / error).
- Every script needs tests in `tests/`. Use `example.com` addresses, `+880 1700-000000` style
  fake numbers and invented names in fixtures. Never commit real CVs.
