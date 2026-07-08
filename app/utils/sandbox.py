"""Materializes agent-proposed file changes onto disk and runs pytest for real.

This is what turns the Testing/Debug loop from "an LLM guessing" into an
actual verification step: the Coding Agent's proposed files are written into
the repository's working copy, and `pytest` is genuinely executed as a
subprocess against it.
"""
import asyncio
import os
from pathlib import Path
from typing import Any


def materialize_files(base_path: str, file_changes: list[dict[str, Any]]) -> list[str]:
    """Write/delete files from an agent's `file_changes` list onto disk.

    Returns the list of absolute paths that were touched.
    """
    touched: list[str] = []
    root = Path(base_path).resolve()
    root.mkdir(parents=True, exist_ok=True)

    for change in file_changes:
        rel_path = change["path"].lstrip("/")
        target = (root / rel_path).resolve()

        # Guard against path traversal outside the repo working copy.
        if root not in target.parents and target != root:
            raise ValueError(f"Refusing to write outside repo root: {rel_path}")

        action = change.get("action", "modify")
        if action == "delete":
            if target.exists():
                target.unlink()
            continue

        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(change.get("content", ""), encoding="utf-8")
        touched.append(str(target))

    return touched


async def run_pytest(base_path: str, timeout_seconds: int = 120) -> tuple[bool, str]:
    """Run `pytest` in `base_path` as a subprocess. Returns (passed, combined_output)."""
    if not os.path.isdir(base_path):
        return False, f"Repository path does not exist: {base_path}"

    try:
        proc = await asyncio.create_subprocess_exec(
            "python",
            "-m",
            "pytest",
            "-q",
            "--tb=short",
            cwd=base_path,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
        stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=timeout_seconds)
        output = stdout.decode("utf-8", errors="replace")
        passed = proc.returncode == 0
        return passed, output
    except TimeoutError:
        return False, f"pytest timed out after {timeout_seconds}s"
    except FileNotFoundError:
        return False, "pytest is not installed in this environment"
