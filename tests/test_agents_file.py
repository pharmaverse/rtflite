"""The instructions in `AGENTS.md` must be correct."""

import re
from pathlib import Path

ROOT = Path(__file__).parents[1]
TEXT = (ROOT / "AGENTS.md").read_text(encoding="utf-8")


def test_paths_exist():
    paths = re.findall(r"`([\w.]+/[\w./-]*|[\w-]+\.(?:md|toml))`", TEXT)
    paths += re.findall(r"(?:sh|python|pytest) ([\w-]+/[\w./-]+)", TEXT)
    assert len(paths) > 20
    assert [path for path in paths if not (ROOT / path).exists()] == []


def test_commands_are_the_commands_of_ci():
    block = re.search(r"CI runs these commands:\n\n```bash\n(.*?)```", TEXT, re.DOTALL)
    assert block
    commands = {line.removeprefix("uv run ") for line in block[1].splitlines()}
    workflows = "\n".join(
        path.read_text(encoding="utf-8")
        for path in (ROOT / ".github" / "workflows").glob("*.yml")
    )
    programs = r"(?:pytest|ruff|mypy|vulture|python scripts)\b"
    in_ci = re.findall(rf"^ +(?:uv run )?({programs}[^:\n]*)$", workflows, re.M)
    options = r" --(?:cov|cov-report|output-format)=\S+"
    assert commands == {re.sub(options, "", command) for command in in_ci}
