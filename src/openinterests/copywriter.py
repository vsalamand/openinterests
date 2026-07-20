from __future__ import annotations

import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from openinterests.read import Read
from openinterests.read_model import ReadModel, read_from_model
from openinterests.validate import validate_read
from openinterests.renderers.long_form import render_long_form
from openinterests.prompt import build_repair_message

REPO = Path(__file__).resolve().parent.parent.parent
LINT = REPO / "scripts" / "brief_lint.py"


@dataclass
class CopywriterResult:
    read: "Read | None"
    ok: bool
    attempts: int
    violations: list = field(default_factory=list)
    transcript: list = field(default_factory=list)


def run_lint(read: Read, state_path: str) -> list:
    brief = render_long_form(read)
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as f:
        f.write(brief)
        tmp = f.name
    try:
        res = subprocess.run(
            [sys.executable, str(LINT), tmp, "--state", state_path],
            capture_output=True, text=True,
        )
    finally:
        Path(tmp).unlink(missing_ok=True)
    if res.returncode == 0:
        return []
    lines = [ln.strip() for ln in res.stdout.splitlines() if ln.strip().startswith("- ")]
    return lines or [res.stdout.strip() or "lint failed"]


def gate(read: Read, state: dict, state_path: str) -> list:
    return validate_read(read, state) + run_lint(read, state_path)


def generate_read(state: dict, state_path: str, *, client, system_blocks, user_text,
                  model: str = "claude-opus-4-8", max_attempts: int = 3) -> CopywriterResult:
    messages = [{"role": "user", "content": user_text}]
    best: "Read | None" = None
    violations: list = []
    transcript: list = []
    for attempt in range(1, max_attempts + 1):
        resp = client.messages.parse(
            model=model,
            max_tokens=16000,
            thinking={"type": "adaptive"},
            system=system_blocks,
            messages=messages,
            output_format=ReadModel,
        )
        model_out: ReadModel = resp.parsed_output
        read = read_from_model(model_out)
        best = read
        transcript.append(model_out.model_dump())
        violations = gate(read, state, state_path)
        if not violations:
            return CopywriterResult(read=read, ok=True, attempts=attempt,
                                    violations=[], transcript=transcript)
        messages.append({"role": "assistant", "content": model_out.model_dump_json()})
        messages.append({"role": "user", "content": build_repair_message(violations)})
    return CopywriterResult(read=best, ok=False, attempts=max_attempts,
                            violations=violations, transcript=transcript)
