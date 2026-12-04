# Contributing to hr-recruiting-skills

Thank you for helping! New checks, new skills, fixes, redacted fixtures and clearer docs are
all welcome. Comment on an issue before you start so nobody else picks the same one.

## Good first issues

1. jd_lint.py: `--lang` option with a Bangla word list
2. jd_lint.py: configurable word lists loaded from a JSON file
3. resume_screen.py: PDF text input via an optional `pdftotext` call
4. resume_screen.py: `--explain` flag that prints every matched synonym
5. scorecard_aggregate.py: weighted competencies
6. offer_check.py: India and Pakistan reference checklists
7. New skill: reference-check question sets (see roadmap)
8. build_kit.py: role-level presets (junior, senior, manager)

## Development setup

```bash
git clone https://github.com/saizul/hr-recruiting-skills.git
cd hr-recruiting-skills
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
python tools/validate_skills.py
ruff check . && ruff format --check .
pytest
```

## Write a new skill

1. Copy `templates/skill/` to `skills/<your-skill>/` and rename it in the frontmatter.
2. Write the description with a clear "Use when ..." sentence.
3. Keep `SKILL.md` under 400 lines; move detail to `references/`.
4. Add the skill to `.claude-plugin/marketplace.json` and add tests for its script.

## Quality bar

- Scripts are read-only, offline and standard-library only.
- Findings say what is wrong, where, and how to fix it.
- No real customer data, tokens or IP addresses in fixtures.

## Pull request process

Run the validator, ruff and pytest locally, update `CHANGELOG.md` under *Unreleased*, and
describe what you tested in the PR.
