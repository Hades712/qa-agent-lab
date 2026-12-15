import csv
import io
from pathlib import Path

import pytest

from agent import testgen
from agent.testgen import generate_offline, parse_story, to_csv, to_markdown

STORY_PATH = Path(__file__).parent.parent / "requirements" / "cart_discounts.md"


@pytest.fixture
def story():
    return parse_story(STORY_PATH.read_text(encoding="utf-8"))


def test_parse_story_reads_title_and_criteria(story):
    assert story.title.startswith("User story")
    assert len(story.criteria) == 10


def test_parse_story_without_criteria_fails():
    with pytest.raises(ValueError):
        parse_story("# Title only")


def test_every_criterion_has_a_positive_case(story):
    cases = generate_offline(story)
    covered = {c.requirement for c in cases if c.type == "positive"}
    assert covered == {f"AC{i}" for i in range(1, 11)}


def test_limits_produce_boundary_cases(story):
    cases = generate_offline(story)
    boundary_refs = {c.requirement for c in cases if c.type == "boundary"}
    assert {"AC2", "AC4", "AC8"} <= boundary_refs


def test_ids_are_unique_and_sequential(story):
    cases = generate_offline(story)
    assert [c.id for c in cases] == [f"TC-{i:03d}" for i in range(1, len(cases) + 1)]


def test_csv_export_round_trips(story):
    cases = generate_offline(story)
    rows = list(csv.DictReader(io.StringIO(to_csv(cases))))
    assert len(rows) == len(cases)
    assert rows[0]["id"] == "TC-001"


def test_markdown_export_has_header(story):
    output = to_markdown(generate_offline(story))
    assert output.startswith("| ID | Type |")


def test_ai_mode_without_key_falls_back_to_offline(story, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert testgen.generate_ai(story) == generate_offline(story)


def test_ai_response_parsing_skips_invalid_items():
    raw = (
        'Here you go: [{"title": "a", "type": "negative", "steps": "s", '
        '"expected": "e", "requirement": "AC1"}, {"title": "b", "type": "weird", '
        '"steps": "s", "expected": "e", "requirement": "AC2"}]'
    )
    cases = testgen._parse_ai_cases(raw, start_index=5)
    assert len(cases) == 1
    assert cases[0].id == "TC-005"


def test_cli_writes_csv(tmp_path):
    out = tmp_path / "cases.csv"
    assert testgen.main([str(STORY_PATH), "--format", "csv", "--out", str(out)]) == 0
    assert out.read_text(encoding="utf-8").startswith("id,title,type")
