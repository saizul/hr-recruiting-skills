# hr-recruiting-skills

[![CI](https://github.com/saizul/hr-recruiting-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/saizul/hr-recruiting-skills/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/saizul/hr-recruiting-skills?sort=semver)](https://github.com/saizul/hr-recruiting-skills/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Stars](https://img.shields.io/github/stars/saizul/hr-recruiting-skills?style=social)](https://github.com/saizul/hr-recruiting-skills/stargazers)

**Agent Skills that help Claude Code and Codex run fair, structured hiring: better job ads, blind resume screening with evidence, structured interviews and error-free offer letters.**

Four skills that cover a hiring round from the job ad to the offer. Each one ships a
standard-library-only Python script, so the agent's checks are exact and repeatable, and
every skill keeps a person in charge of the decision.

- **Fair by design.** Bias-word checks for job ads, a blind mode that hides identity and
  protected details from CVs, anchored interview scales, and no automatic rejection anywhere.
- **Private.** Scripts are offline and read-only. CVs and offer letters never leave your machine.
- **Bangladesh-aware.** Handles BDT and lakh amounts, South Asian CV details (date of birth,
  religion, father's name) and a Bangladesh Labour Act reference checklist for offer letters.
- **Tested.** Every script has unit tests, run on Python 3.11-3.13 in CI, plus a validator for
  the skill format and the plugin manifests.

## Skills

| Skill | What it does | Try asking |
| --- | --- | --- |
| [job-description-lint](skills/job-description-lint/SKILL.md) | Flags gendered, exclusionary and ageist words with alternatives, too many must-haves, 5+ years for junior roles, degrees without "or equivalent", missing salary range, location and work model, jargon and readability; scores 0-100 | "Make this job ad inclusive and add what's missing" |
| [resume-screen](skills/resume-screen/SKILL.md) | Scores .txt/.md/.docx CVs against a rubric (skills with synonyms, years from merged date ranges, location), quotes evidence, blind mode, ranked CSV; never auto-rejects | "Blind-screen these 30 CVs for the backend role" |
| [interview-kit](skills/interview-kit/SKILL.md) | Builds STAR questions, probes and anchored 1-4 scales per competency plus a scorecard CSV; aggregates interviewers' scorecards and flags disagreement, gaps and scores without evidence | "Make an interview kit for a support lead, then combine our scores" |
| [offer-letter-check](skills/offer-letter-check/SKILL.md) | Finds missing fields, conflicting salary or probation figures and monthly/annual mismatches; optional Bangladesh Labour Act reference checks | "Check this appointment letter before I send it" |

## Examples

```bash
# Job ad: score and list fixes
python3 skills/job-description-lint/scripts/jd_lint.py job.md
# Score 0/100  words=80  reading ease=45.1  must-haves=11
# [ERROR] ageist (line 3): 'young'  -> remove; describe the work instead
# [ERROR] missing (doc): no salary range ('negotiable'/'competitive' is not a range) ...

# Resumes: blind screen, ranked CSV, private key file to re-identify later
python3 skills/resume-screen/scripts/resume_screen.py --print-rubric > rubric.json
python3 skills/resume-screen/scripts/resume_screen.py rubric.json cvs/ --blind --csv shortlist.csv --key-out key.json
# #1 C001  score 90.0  years 7.8
#    + REST API: - Built FastAPI services and a RESTful API used by 40,000 users
# #3 C002  score 45.0  years 3.6
#    ? must-have not found: Python

# Interviews: build the kit, then aggregate everyone's scorecards
python3 skills/interview-kit/scripts/build_kit.py --role "Support Lead" \
  --competencies "communication,ownership,customer focus" --out kit.md --scorecard scorecard.csv
python3 skills/interview-kit/scripts/scorecard_aggregate.py rina.csv tanvir.csv
#   [disagreement] C001 / ownership: Rina=4, Tanvir=2

# Offer letter: gaps, conflicts and Bangladesh reference points
python3 skills/offer-letter-check/scripts/offer_check.py offer.docx --country bd
# [ERROR] salary-conflict: different monthly salary amounts: 40,000, 45,000
# [WARNING] bd-probation: probation 360 days; Labour Act s.4 allows 6 months ...
```

## Install

### Claude Code: plugin marketplace (recommended)

```text
/plugin marketplace add saizul/hr-recruiting-skills
/plugin install hr-recruiting-skills@hr-recruiting-skills
```

Plugin skills are namespaced, e.g. `/hr-recruiting-skills:resume-screen`. Claude also picks them up when your
request matches a skill's description.

### Claude Code: copy the skills

```bash
git clone https://github.com/saizul/hr-recruiting-skills.git
mkdir -p ~/.claude/skills && cp -r hr-recruiting-skills/skills/* ~/.claude/skills/
```

Each release has one zip per skill and an all-skills zip under
[Releases](https://github.com/saizul/hr-recruiting-skills/releases).

### Codex CLI

```bash
git clone https://github.com/saizul/hr-recruiting-skills.git
mkdir -p ~/.agents/skills && cp -r hr-recruiting-skills/skills/* ~/.agents/skills/
```

[AGENTS.md](AGENTS.md) explains how Codex and other agents should use these skills.

### Any other agent

The skills follow the open [Agent Skills format](https://agentskills.io/specification): a
folder with `SKILL.md`, `scripts/` and `references/`. Every script also works on its own
with `--help`.

## How skills work

At startup the agent loads only each skill's `name` and `description`. When a request
matches, it reads that `SKILL.md` and follows its workflow; `references/` is read only when
a step points to it. Scripts run as normal commands, so their output is exact and repeatable.

## FAQ

**Will this reject candidates automatically?**
No. The resume screen ranks and explains; missing items are listed as "to verify". A person
reviews every candidate and makes every decision. Laws such as the EU AI Act, GDPR Article 22
and NYC Local Law 144 expect human oversight for hiring tools.

**Does it read PDFs?**
Not directly (no dependencies). Convert with `pdftotext cv.pdf cv.txt` or save as .docx.

**Is the Bangladesh Labour Act check legal advice?**
No. It is a reference checklist of common points with section numbers. Confirm terms with a
qualified lawyer or HR adviser.

**Do the scripts send data anywhere?**
No. They are offline and read-only.

## Roadmap

Ideas for new skills and checks (good first contributions):

- `reference-check` - structured reference call questions and notes template
- `onboarding-plan` - 30/60/90-day plans from the job description
- `job-ad-bangla` - Bangla word lists for job-description-lint
- `salary-band-builder` - consistent salary bands from a levels table
- `exit-interview-analysis` - themes from exit interview notes

## Contributing

New checks, fixtures (invented, never real CVs) and fixes are welcome. See
[CONTRIBUTING.md](CONTRIBUTING.md):

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
python tools/validate_skills.py && ruff check . && ruff format --check . && pytest
```

Please follow the [Code of Conduct](CODE_OF_CONDUCT.md) and report security issues privately
as described in [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE) (c) Saizul Amin
