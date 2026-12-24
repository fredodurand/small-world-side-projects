"""Test setup: the lane's modules are plain files, so their folder goes on the import path; every test gets
its own work directory and its own download inventory, so no test touches real downloads or sources.json."""
import sys
from pathlib import Path

import pytest

LANE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LANE))
sys.path.insert(0, str(Path(__file__).resolve().parent))


@pytest.fixture(autouse=True)
def isolated_work(tmp_path, monkeypatch):
    import fetch
    monkeypatch.setenv("SKI_WORK", str(tmp_path / "work"))
    monkeypatch.setattr(fetch, "SOURCES_JSON", tmp_path / "sources.json")
    return tmp_path / "work"
