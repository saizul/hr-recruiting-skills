import csv
import io
import json
from datetime import date

from conftest import FIXTURES, load_script, run_script

SKILL, SCRIPT = "resume-screen", "resume_screen.py"
mod = load_script(SKILL, SCRIPT)
DIR = FIXTURES / SKILL
RUBRIC = json.loads((DIR / "rubric.json").read_text())
TODAY = date(2026, 12, 1)


def test_read_docx():
    text = mod.read_text(DIR / "chandan.docx")
    assert "Chandan Das" in text and "REST APIs & ETL" in text


def test_experience_merges_overlaps():
    months, ranges = mod.experience_months("A, 2018 - 2020\nB, 2020 - 2023\n", TODAY)
    assert months == 72 and len(ranges) == 2
    months, _ = mod.experience_months("Jan 2021 - Present\n03/2019 - 12/2020", TODAY)
    assert months == 72 + 22
    months, _ = mod.experience_months("2021-05 - 2023-01, Sept 2023 to Nov 2023", TODAY)
    assert months == 21 + 3  # May 2021..Jan 2023 inclusive


def test_experience_ignores_future_and_backwards():
    assert mod.experience_months("2025 - 2030\n2022 - 2020", TODAY)[0] == 0


def test_skill_matching_whole_words():
    assert mod.find_skill("Skills: CSS, HTML", ["C"]) is None
    assert mod.find_skill("Skills: C++, Go", ["C++"]) == "Skills: C++, Go"
    assert mod.find_skill("Built in FastAPI", ["Python", "fastapi"]) == "Built in FastAPI"


def test_redact_hides_identity_keeps_dates():
    text = (DIR / "ayesha.md").read_text()
    blind, n = mod.redact(text)
    for secret in ("Ayesha", "example.com", "1700", "linkedin", "1995", "Religion", "Unmarried"):
        assert secret not in blind, secret
    assert "03/2019 - 12/2020" in blind and "Jan 2021 - Present" in blind
    assert n >= 6


def test_screen_ranking_and_blind_ids():
    files = mod.collect([str(DIR)])
    rows = mod.screen(RUBRIC, files, blind=True, today=TODAY)
    assert [r["candidate"] for r in rows] == ["C001", "C003", "C002"]
    assert rows[0]["years"] == 7.8 and rows[0]["file"] == ""
    last = rows[-1]
    assert last["missing_must_have"] == ["Python", "SQL"]
    assert "location not stated" in last["to_verify"]
    assert all(r["score"] > 0 for r in rows)  # nobody is dropped


def test_weights_and_empty_rubric():
    res = mod.score_resume("Python", {"must_have": ["Python"]}, TODAY)
    assert res["score"] == 100.0
    assert mod.score_resume("nothing", {}, TODAY)["score"] == 100.0


def test_csv():
    rows = mod.screen(RUBRIC, mod.collect([str(DIR)]), blind=False, today=TODAY)
    data = list(csv.DictReader(io.StringIO(mod.to_csv(rows))))
    assert data[0]["rank"] == "1" and data[-1]["candidate"] == "bilal"


def test_cli(tmp_path):
    out, key = tmp_path / "s.csv", tmp_path / "key.json"
    r = run_script(
        SKILL,
        SCRIPT,
        str(DIR / "rubric.json"),
        str(DIR),
        "--blind",
        "--csv",
        str(out),
        "--key-out",
        str(key),
        "--today",
        "2026-12-01",
        "--json",
    )
    assert r.returncode == 0
    data = json.loads(r.stdout)
    assert data["blind"] is True and len(data["candidates"]) == 3
    assert "Ayesha" not in r.stdout and "ayesha" not in out.read_text()
    assert "ayesha.md" in json.loads(key.read_text())["C001"]
    text = run_script(SKILL, SCRIPT, str(DIR / "rubric.json"), str(DIR / "bilal.txt"), "--today", "2026-12-01")
    assert "Decision support only" in text.stdout
    assert json.loads(run_script(SKILL, SCRIPT, "--print-rubric").stdout)["min_years"] == 3
    assert run_script(SKILL, SCRIPT, str(DIR / "rubric.json")).returncode == 2
    assert run_script(SKILL, SCRIPT, str(DIR / "rubric.json"), str(tmp_path / "nope")).returncode == 2
