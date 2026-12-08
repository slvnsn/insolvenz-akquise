import shutil
from pathlib import Path

import pytest

from akquise.config import lade_config

HIER = Path(__file__).parent


@pytest.fixture
def cfg(tmp_path):
    c = lade_config()
    (tmp_path / "eingang").mkdir()
    shutil.copy(HIER / "beispiele.txt", tmp_path / "eingang" / "beispiele.txt")
    c["datenbank"] = str(tmp_path / "test.sqlite")
    c["quelle"].update(typ="ordner", eingang=str(tmp_path / "eingang"), archiv=str(tmp_path / "archiv"))
    c["versand"].update(modus="dry_run", echt_senden=False, ausgang=str(tmp_path / "ausgang"))
    return c
