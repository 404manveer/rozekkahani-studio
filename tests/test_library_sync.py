import base64, json, os, shutil

import pytest

from assetlib import registry as R, sync
from mystery.studio_store import SQLite


def make(root, ids):
    "a small library with one real file per character"
    assets = []
    for aid in ids:
        rel = "library/assets/%s/v1/front.webp" % aid
        os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
        with open(os.path.join(root, rel), "wb") as f:
            f.write(b"picture of " + aid.encode())
        assets.append({"id": aid, "status": "approved"})
    with open(os.path.join(root, sync.REGISTRY), "w") as f:
        json.dump({"schema_version": 1, "assets": assets}, f)


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setattr(R, "validate", lambda reg, root: [])
    db = SQLite(tmp_path / "lib.db")
    db.run(sync.TABLE)
    return db, str(tmp_path / "a"), str(tmp_path / "b")


def test_saved_characters_come_back_unchanged(world):
    db, a, b = world
    make(a, ["MAN_1", "PARROT_1"])
    assert sync.push(db, a) == 3
    assert sync.pull(db, b) == 3
    for path in sync.local_files(a):
        assert open(os.path.join(a, path), "rb").read() == open(os.path.join(b, path), "rb").read()


def test_a_push_never_loses_a_saved_character(world):
    db, a, _ = world
    make(a, ["MAN_1", "PARROT_1"])
    sync.push(db, a)
    shutil.rmtree(a)
    make(a, ["MAN_1"])
    with pytest.raises(sync.Refused):
        sync.push(db, a)
    with pytest.raises(sync.Refused):
        sync.push(db, a + "-empty")
    assert db.run("SELECT COUNT(*) AS n FROM library_files")[0][0]["n"] == 3


@pytest.mark.parametrize("path", ["../outside", "library/assets/../../outside", "mystery/writer.py"])
def test_pull_writes_nothing_outside_the_library(world, path):
    db, _, b = world
    db.run("INSERT INTO library_files VALUES (?,?,?,0)", path, "x", base64.b64encode(b"x").decode())
    with pytest.raises(sync.Refused):
        sync.pull(db, b)
    assert not os.path.exists(b)


def test_no_database_set_is_an_error_not_an_empty_library(monkeypatch, capsys):
    monkeypatch.delenv("STUDIO_D1_ID", raising=False)
    monkeypatch.delenv("LIBRARY_DB", raising=False)
    assert sync.main(["sync", "pull"]) == 1
