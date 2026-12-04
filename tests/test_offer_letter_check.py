import json
import zipfile

from conftest import FIXTURES, load_script, run_script

SKILL, SCRIPT = "offer-letter-check", "offer_check.py"
mod = load_script(SKILL, SCRIPT)
DIR = FIXTURES / SKILL
GOOD = (DIR / "good-offer.md").read_text()
BAD = (DIR / "bad-offer.txt").read_text()


def codes(text, country=""):
    return {f["code"] for f in mod.check(text, country)["findings"]}


def test_good_offer_clean():
    assert codes(GOOD, "bd") == set()


def test_missing_fields():
    c = codes(BAD)
    for key in ("start_date", "notice", "leave", "benefits", "location", "signatory", "acceptance"):
        assert f"missing-{key}" in c, key
    assert "missing-title" not in c  # "job of Sales Executive"
    assert "missing-salary" not in c and "missing-currency" not in c


def test_salary_conflicts():
    assert "salary-conflict" in codes(BAD)
    mismatch = GOOD.replace("BDT 600,000 per annum", "BDT 900,000 per annum")
    assert "salary-conflict" in codes(mismatch)
    bonus = GOOD.replace("BDT 600,000 per annum", "BDT 650,000 per annum")
    assert "salary-conflict" not in codes(bonus)  # 13x monthly: bonuses included
    assert mod.to_number("1.2 lakh") == 120000 and mod.to_number("45k") == 45000


def test_allowance_lines_not_counted_as_salary():
    amounts = mod.salary_amounts(GOOD)
    assert {a["amount"] for a in amounts} == {50000.0, 600000.0}


def test_probation_conflict_and_bd_rules():
    c = codes(BAD, "bd")
    assert {
        "probation-conflict",
        "bd-probation",
        "bd-hours",
        "bd-festival-bonus",
        "bd-basic",
        "bd-leave",
        "bd-maternity",
    } <= c
    assert not any(x.startswith("bd-") for x in codes(BAD))


def test_docx(tmp_path):
    body = "".join(f"<w:p><w:r><w:t>{line}</w:t></w:r></w:p>" for line in GOOD.splitlines())
    path = tmp_path / "offer.docx"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml", f"<w:document><w:body>{body}</w:body></w:document>")
    assert "Customer Support Specialist" in mod.read_text(path)
    r = run_script(SKILL, SCRIPT, str(path), "--country", "bd")
    assert r.returncode == 0 and "not legal advice" in r.stdout


def test_cli(tmp_path):
    r = run_script(SKILL, SCRIPT, str(DIR / "bad-offer.txt"), "--json")
    assert r.returncode == 1 and json.loads(r.stdout)["counts"]["error"] >= 8
    assert run_script(SKILL, SCRIPT, str(tmp_path / "none.txt")).returncode == 2
    assert run_script(SKILL, SCRIPT, "-", stdin=GOOD).returncode == 0
