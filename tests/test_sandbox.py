"""Tests for app.utils.sandbox: real file writes + real pytest subprocess execution."""
import pytest

from app.utils.sandbox import materialize_files, run_pytest


def test_materialize_files_writes_and_deletes(tmp_path):
    changes = [
        {"path": "pkg/module.py", "action": "create", "content": "x = 1\n"},
        {"path": "pkg/other.py", "action": "modify", "content": "y = 2\n"},
    ]
    touched = materialize_files(str(tmp_path), changes)
    assert len(touched) == 2
    assert (tmp_path / "pkg" / "module.py").read_text() == "x = 1\n"

    delete_change = [{"path": "pkg/module.py", "action": "delete"}]
    materialize_files(str(tmp_path), delete_change)
    assert not (tmp_path / "pkg" / "module.py").exists()


def test_materialize_files_blocks_path_traversal(tmp_path):
    changes = [{"path": "../../etc/evil.py", "action": "create", "content": "bad"}]
    with pytest.raises(ValueError):
        materialize_files(str(tmp_path), changes)


@pytest.mark.asyncio
async def test_run_pytest_passes_on_trivial_test(tmp_path):
    (tmp_path / "test_trivial.py").write_text("def test_ok():\n    assert 1 + 1 == 2\n")
    passed, output = await run_pytest(str(tmp_path))
    assert passed is True
    assert "1 passed" in output


@pytest.mark.asyncio
async def test_run_pytest_fails_on_broken_test(tmp_path):
    (tmp_path / "test_broken.py").write_text("def test_bad():\n    assert 1 == 2\n")
    passed, output = await run_pytest(str(tmp_path))
    assert passed is False
    assert "failed" in output.lower()
