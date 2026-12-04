import json

from conftest import FIXTURES, load_script, run_script

SKILL, SCRIPT = "job-description-lint", "jd_lint.py"
mod = load_script(SKILL, SCRIPT)
BAD = (FIXTURES / SKILL / "bad-jd.md").read_text()
GOOD = (FIXTURES / SKILL / "good-jd.md").read_text()


def cats(text):
    return {(f["category"], f["message"]) for f in mod.lint(text)["findings"]}


def test_good_jd_is_clean():
    res = mod.lint(GOOD)
    assert res["score"] >= 95
    assert [f for f in res["findings"] if f["severity"] != "info"] == []


def test_bad_wording_flagged():
    msgs = {m.lower() for _, m in cats(BAD)}
    for word in ("'salesman'", "'young'", "'rockstars'", "'digital native'", "'culture fit'", "'he'"):
        assert word in msgs, word
    assert any("age under 28" in m for m in msgs)
    assert any("native english speaker" in m for m in msgs)


def test_overlapping_matches_reported_once():
    res = mod.lint("Applicants aged under 30 only.\n")
    ageist = [f for f in res["findings"] if f["category"] == "ageist"]
    assert len(ageist) == 1


def test_requirements_and_missing():
    res = mod.lint(BAD)
    msgs = " ".join(f["message"] for f in res["findings"])
    assert "5+ years asked for a junior" in msgs
    assert "degree required" in msgs
    assert res["must_haves"] == 11 and "11 must-have" in msgs
    assert "no salary range ('negotiable'" in msgs
    assert "no location" in msgs and "no work model" in msgs
    assert res["score"] < 40


def test_degree_with_equivalent_ok():
    text = GOOD + "\n- Bachelor's degree required, or equivalent practical experience\n"
    assert not any("degree" in f["message"] for f in mod.lint(text)["findings"])


def test_salary_formats():
    for line in ("Salary: BDT 60,000 - 80,000 per month", "Pay: $90k-$110k", "৳ 50,000 to ৳ 70,000"):
        assert not any(
            f["message"].startswith("no salary")
            for f in mod.lint(
                GOOD.replace("Salary: BDT 45,000 - 60,000 per month, plus a yearly festival bonus.", line)
            )["findings"]
        )


def test_no_false_positive_minutes():
    assert not any(f["category"] == "ageist" for f in mod.lint("Reply in under 30 minutes.")["findings"])


def test_reading_ease_and_syllables():
    assert mod.syllables("table") == 2 and mod.syllables("cat") == 1
    assert mod.reading_ease("The cat sat. The dog ran.") > 80
    assert mod.reading_ease("") == 0.0


def test_cli(tmp_path):
    r = run_script(SKILL, SCRIPT, str(FIXTURES / SKILL / "bad-jd.md"), "--json")
    assert r.returncode == 1 and json.loads(r.stdout)["counts"]["error"] > 5
    ok = run_script(SKILL, SCRIPT, str(FIXTURES / SKILL / "good-jd.md"))
    assert ok.returncode == 0 and ok.stdout.startswith("Score")
    assert run_script(SKILL, SCRIPT, str(tmp_path / "missing.md")).returncode == 2
    piped = run_script(SKILL, SCRIPT, "-", stdin="We need a rockstar.")
    assert piped.returncode == 1 and "rockstar" in piped.stdout
