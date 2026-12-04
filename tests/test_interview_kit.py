import csv
import io
import json

from conftest import FIXTURES, load_script, run_script

SKILL = "interview-kit"
kit = load_script(SKILL, "build_kit.py")
agg = load_script(SKILL, "scorecard_aggregate.py")
DIR = FIXTURES / SKILL


def test_build_uses_bank_and_generic():
    comps = kit.normalise(json.loads((DIR / "comps.json").read_text()))
    assert [c["name"] for c in comps] == ["communication", "ownership", "customer focus", "Zendesk"]
    built = kit.build("Support Lead", comps)
    assert built[0]["anchors"] == kit.BANK["communication"]["anchors"]
    assert "Zendesk" in built[3]["questions"][0] and "help-desk macros" in built[3]["anchors"][2]
    assert all(len(k["anchors"]) == 4 for k in built)


def test_normalise_dedupes():
    assert len(kit.normalise(["Teamwork", "teamwork", "", {"name": " "}])) == 1


def test_markdown_and_scorecard():
    built = kit.build("R", kit.normalise(["teamwork", "integrity"]))
    md = kit.to_markdown("R", built, 40)
    assert md.startswith("# Interview kit: R") and "| 4 |" in md and "## Do not ask" in md
    rows = list(csv.DictReader(io.StringIO(kit.to_scorecard(built))))
    assert [r["competency"] for r in rows] == ["teamwork", "integrity"]


def test_build_cli(tmp_path):
    out, card = tmp_path / "kit.md", tmp_path / "card.csv"
    r = run_script(
        SKILL,
        "build_kit.py",
        "--role",
        "QA",
        "--competencies",
        "problem solving,SQL",
        "--out",
        str(out),
        "--scorecard",
        str(card),
    )
    assert r.returncode == 0 and "SQL" in out.read_text() and "problem solving" in card.read_text()
    assert "integrity" in run_script(SKILL, "build_kit.py", "--list").stdout
    assert run_script(SKILL, "build_kit.py").returncode == 2
    j = run_script(SKILL, "build_kit.py", "--competencies", "adaptability", "--json")
    assert json.loads(j.stdout)["kit"][0]["competency"] == "adaptability"


def test_aggregate_flags():
    rows = agg.load([str(DIR / "rina.csv"), str(DIR / "tanvir.csv")])
    res = agg.aggregate(rows)
    c1 = res["candidates"]["C001"]
    assert c1["competencies"]["ownership"]["mean"] == 3.0 and c1["overall"] == 3.0
    flags = {(f["type"], f["candidate"], f["competency"]) for f in res["flags"]}
    assert ("disagreement", "C001", "ownership") in flags
    assert ("disagreement", "C001", "customer focus") in flags
    assert ("no evidence", "C001", "ownership") in flags
    assert ("invalid", "C002", "ownership") in flags
    assert ("missing", "C002", "customer focus") in flags
    assert ("low score", "C002", "communication") in flags
    assert ("disagreement", "C002", "communication") not in flags  # 1 vs 2 is within spread


def test_expected_competency_missing():
    rows = agg.load([str(DIR / "rina.csv")])
    res = agg.aggregate(rows, expected=["communication", "teamwork"])
    assert res["candidates"]["C001"]["competencies"]["teamwork"]["n"] == 0
    assert any(f["competency"] == "teamwork" and f["type"] == "missing" for f in res["flags"])


def test_aggregate_cli(tmp_path):
    r = run_script(SKILL, "scorecard_aggregate.py", str(DIR / "rina.csv"), str(DIR / "tanvir.csv"), "--json")
    assert r.returncode == 1 and json.loads(r.stdout)["flags"]
    clean = run_script(SKILL, "scorecard_aggregate.py", str(DIR / "rina.csv"), "--spread", "3")
    assert clean.returncode == 0 and "C001: overall 3.0" in clean.stdout
    bad = tmp_path / "bad.csv"
    bad.write_text("name,score\nx,1\n")
    assert run_script(SKILL, "scorecard_aggregate.py", str(bad)).returncode == 2
