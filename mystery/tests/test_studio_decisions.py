"""Owner decisions must affect exactly the story and publication attempt the owner saw."""
import pytest

from mystery import studio
from mystery.studio_store import Changed, SQLite, Store, MIGRATIONS, statements


@pytest.fixture
def store():
    db = Store(SQLite(":memory:"))
    db.create(dict(id="abc", genre="horror", status="ready", stage="done"), 1)
    db.put_episode("abc", 1, "test", {"shots": [{"narration": "demo"}]}, 1)
    return db


def assert_untouched(store):
    assert store.load("abc")["status"] == "ready"
    assert store.stock() == 1
    assert len(store.requests()) == 1
    assert not store.db.run("SELECT id FROM outbox")[0]


@pytest.mark.parametrize("replace", [False, True])
def test_another_save_cannot_authorize_a_stale_decision(store, replace):
    old = store.load("abc")
    key = "abc:regenerate:1" if replace else "abc:reject:1"
    store.request(key, "abc", "regenerate" if replace else "reject", "", 2)
    store.save(dict(old, title="Concurrent save"), 3)
    fresh = dict(old, id="new", status="working") if replace else None
    with pytest.raises(Changed):
        store.decide(dict(old, status="withdrawn" if replace else "working"), 4,
                     request=key, answer="done", message="done", withdraw=True, fresh=fresh)
    assert_untouched(store)
    assert store.load("abc")["title"] == "Concurrent save"
    assert store.load("new") is None


def test_replacement_collision_rolls_back_every_write(store):
    original = store.load("abc")
    fresh = dict(original, id="taken", status="working")
    store.create(fresh, 2)
    key = "abc:regenerate:1"
    store.request(key, "abc", "regenerate", "", 3)
    with pytest.raises(Changed):
        store.decide(dict(original, status="withdrawn"), 4, request=key,
                     answer="done", message="done", withdraw=True, fresh=fresh)
    assert_untouched(store)
    assert store.load("abc") == original
    # The pending request can be retried with a different generated ID.
    assert store.decide(dict(original, status="withdrawn"), 5, request=key,
                        answer="done", message="done", withdraw=True, fresh=dict(fresh, id="new"))
    assert store.load("new")["status"] == "working" and not store.requests()


def unclear(store):
    # Same clock and job name on purpose. Neither identifies an attempt.
    assert store.take("same-job", 5)
    store.stale(5000, 1)
    return store.episode("abc", 1).get("attempt_id", "5")


@pytest.mark.parametrize("action,expected", [("posted", "published"), ("notposted", "ready")])
def test_late_owner_answer_cannot_decide_a_different_attempt(store, action, expected):
    first = unclear(store)
    assert store.give_back("abc", 1, "same-job", 6)
    latest = unclear(store)

    def answer(attempt):
        return studio.decision(store, None, dict(id=f"abc:out:1:{attempt}",
                               story_id="abc", action=action, note="1"), 10)

    for stale in (first, "5", ""):
        assert answer(stale) != "Noted."
        assert store.episode("abc", 1)["status"] == "unclear"
    assert answer(latest) == "Noted."
    assert store.episode("abc", 1)["status"] == expected
    assert answer(latest) == "Noted."


def test_migration_backfills_open_attempts_once():
    db = SQLite(":memory:")
    db.run("CREATE TABLE studio_migrations (version TEXT PRIMARY KEY, at INTEGER NOT NULL)")
    for version, path in MIGRATIONS:
        if version.startswith("0004"):
            break
        for sql in statements(path):
            db.run(sql)
        db.run("INSERT INTO studio_migrations VALUES (?,0)", version)
    for part, state in enumerate(("publishing", "unclear"), 1):
        db.run("INSERT INTO episodes (story_id,part,status,text_key,title,script,token) VALUES ('abc',?,?,?,'test','{}','job')",
               part, state, str(part))
    attempts = [Store(db).episode("abc", n)["attempt_id"] for n in (1, 2)]
    assert all(len(a) == 24 for a in attempts) and attempts[0] != attempts[1]
    assert Store(db).episode("abc", 2)["attempt_id"] == attempts[1]


@pytest.mark.parametrize("action", ["posted", "notposted"])
def test_attempt_changes_between_read_and_write(store, monkeypatch, action):
    attempt = unclear(store)
    read = store.episode
    def race(story_id, part):
        snapshot = read(story_id, part)
        monkeypatch.setattr(store, "episode", read)
        assert store.give_back(story_id, part, "same-job", 6)
        assert unclear(store) != attempt
        return snapshot
    monkeypatch.setattr(store, "episode", race)
    row = dict(id=f"abc:out:1:{attempt}", story_id="abc", action=action, note="1")
    assert studio.decision(store, None, row, 10) != "Noted."
    assert read("abc", 1)["status"] == "unclear"
    assert store.load("abc")["status"] == "ready"
