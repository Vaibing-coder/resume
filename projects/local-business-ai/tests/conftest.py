from pathlib import Path

import pytest

from db import BusinessDB


@pytest.fixture
def database(tmp_path: Path):
    db = BusinessDB(tmp_path / "business.sqlite3")
    db.initialize()
    yield db
    db.close()
