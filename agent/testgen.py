"""Test case generator: turns a user story into reviewable test cases.

Two modes:
- offline (default): deterministic rules, no API key needed, used in CI
- ai (--ai): asks an LLM for richer cases, validated and merged with the offline baseline

Every generated case is a draft for a human tester to review, not a final verdict.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

CASE_TYPES = ("positive", "negative", "boundary")
DEFAULT_MODEL = os.environ.get("QA_AGENT_MODEL", "claude-sonnet-5-5")

NEGATIVE_HINTS = ("must not", "cannot", "rejected", "must be", "at least", "greater than")
BOUNDARY_PATTERNS = (
    re.compile(r"cannot exceed (\d+(?:\.\d+)?)", re.I),
    re.compile(r"at least (\d+(?:\.\d+)?)", re.I),
    re.compile(r"(\d+(?:\.\d+)?) or more", re.I),
    re.compile(r"greater than (\w+)", re.I),
)


@dataclass(frozen=True)
class TestCase:
    id: str
    title: str
    type: str
    steps: str
    expected: str
    requirement: str


@dataclass(frozen=True)
class Story:
    title: str
    criteria: list[str]


def parse_story(text: str) -> Story:
    """Read a markdown user story: first heading + numbered acceptance criteria."""
    title_match = re.search(r"^#\s+(.+)$", text, re.M)
    title = title_match.group(1).strip() if title_match else "Untitled story"
    criteria = [m.group(1).strip() for m in re.finditer(r"^\s*\d+\.\s+(.+)$", text, re.M)]
    if not criteria:
        raise ValueError("No numbered acceptance criteria found")
    return Story(title=title, criteria=criteria)


def _boundary_values(criterion: str) -> list[str]:
    values: list[str] = []
    for pattern in BOUNDARY_PATTERNS:
        for match in pattern.finditer(criterion):
            raw = match.group(1)
            if raw.lower() == "zero":
                raw = "0"
            values.append(raw)
    return values


def generate_offline(story: Story) -> list[TestCase]:
    """Deterministic baseline: one positive case per criterion,
    plus negative and boundary cases where the wording calls for them."""
    cases: list[TestCase] = []

    def add(title: str, case_type: str, steps: str, expected: str, ref: str) -> None:
        cases.append(
            TestCase(
                id=f"TC-{len(cases) + 1:03d}",
                title=title,
                type=case_type,
                steps=steps,
                expected=expected,
                requirement=ref,
            )
        )

    for index, criterion in enumerate(story.criteria, start=1):
        ref = f"AC{index}"
        add(
            f"Verify: {criterion}",
            "positive",
            f"Set up the cart so that the condition in {ref} applies, then perform the action.",
            criterion,
            ref,
        )
        lowered = criterion.lower()
        if any(hint in lowered for hint in NEGATIVE_HINTS):
            add(
                f"Reject input that breaks {ref}",
                "negative",
                f"Perform the action with input that violates {ref}.",
                "The action is rejected with a clear error and the cart stays unchanged.",
                ref,
            )
        for value in _boundary_values(criterion):
            add(
                f"Boundary around {value} for {ref}",
                "boundary",
                f"Test the values just below, exactly at and just above {value}.",
                f"Behaviour switches exactly at the limit described in {ref}.",
                ref,
            )
    return cases


def _build_prompt(story: Story) -> str:
    criteria = "\n".join(f"AC{i}. {c}" for i, c in enumerate(story.criteria, start=1))
    return (
        "You are a senior QA engineer. Write test cases for this user story.\n"
        f"Story: {story.title}\nAcceptance criteria:\n{criteria}\n\n"
        "Return only a JSON array. Each item has keys: title, type "
        "(positive|negative|boundary), steps, expected, requirement (e.g. AC3). "
        "Cover edge cases a junior tester would miss. Do not invent features."
    )


def _parse_ai_cases(raw: str, start_index: int) -> list[TestCase]:
    match = re.search(r"\[.*\]", raw, re.S)
    if not match:
        raise ValueError("Model response did not contain a JSON array")
    items = json.loads(match.group(0))
    cases: list[TestCase] = []
    for item in items:
        if item.get("type") not in CASE_TYPES:
            continue
        if not all(item.get(k) for k in ("title", "steps", "expected", "requirement")):
            continue
        cases.append(
            TestCase(
                id=f"TC-{start_index + len(cases):03d}",
                title=str(item["title"]),
                type=item["type"],
                steps=str(item["steps"]),
                expected=str(item["expected"]),
                requirement=str(item["requirement"]),
            )
        )
    return cases


def generate_ai(story: Story, model: str = DEFAULT_MODEL) -> list[TestCase]:
    """Offline baseline plus LLM suggestions. Falls back to the baseline on any error."""
    baseline = generate_offline(story)
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ANTHROPIC_API_KEY not set, using offline mode only", file=sys.stderr)
        return baseline
    try:
        import anthropic  # optional dependency

        client = anthropic.Anthropic()
        response = client.messages.create(
            model=model,
            max_tokens=2000,
            messages=[{"role": "user", "content": _build_prompt(story)}],
        )
        text = "".join(block.text for block in response.content if block.type == "text")
        return baseline + _parse_ai_cases(text, start_index=len(baseline) + 1)
    except Exception as error:  # noqa: BLE001 - any failure must fall back safely
        print(f"AI generation failed ({error}), using offline mode only", file=sys.stderr)
        return baseline


def to_csv(cases: list[TestCase]) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(asdict(cases[0]).keys()))
    writer.writeheader()
    for case in cases:
        writer.writerow(asdict(case))
    return buffer.getvalue()


def to_markdown(cases: list[TestCase]) -> str:
    lines = ["| ID | Type | Title | Expected | Req |", "| --- | --- | --- | --- | --- |"]
    for c in cases:
        lines.append(f"| {c.id} | {c.type} | {c.title} | {c.expected} | {c.requirement} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate test cases from a user story")
    parser.add_argument("story", type=Path, help="Path to a markdown user story")
    parser.add_argument("--format", choices=("md", "csv"), default="md")
    parser.add_argument("--out", type=Path, help="Write to a file instead of stdout")
    parser.add_argument("--ai", action="store_true", help="Add LLM-generated cases")
    args = parser.parse_args(argv)

    story = parse_story(args.story.read_text(encoding="utf-8"))
    cases = generate_ai(story) if args.ai else generate_offline(story)
    output = to_csv(cases) if args.format == "csv" else to_markdown(cases)

    if args.out:
        args.out.write_text(output, encoding="utf-8")
        print(f"Wrote {len(cases)} test cases to {args.out}")
    else:
        sys.stdout.write(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
