import copy, json, os, sys, tempfile, shutil
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pytest
from PIL import Image, ImageDraw
from assetlib import registry as R, selector, grow, variant

PASS3 = [dict(name=n, result="PASS", evidence="test") for n in ("identity", "opacity", "style")]
LIC = dict(source="test", commercial_use=True)


def img(path, color, seed=0):
    im = Image.new("RGBA", (600, 800), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.ellipse((100 + seed * 7, 100, 500, 700), fill=color); d.rectangle((200, 300 + seed * 11, 400, 500), fill=(255 - color[0], 40, 40, 255))
    im.save(path); return path


@pytest.fixture
def lib(tmp_path):
    root = tmp_path / "root"; (root / "library").mkdir(parents=True)
    return str(root), {"schema_version": 1, "assets": []}


def meta(cat="boy", role="base", parent=None, **attrs):
    return dict(category=cat, role=role, parent_id=parent, description="A test character for unit tests, %s" % cat, style="warm storybook",
                attributes={**dict(age_range="8-12", hair="black", skin="fair", clothing="red shirt"), **attrs}, poses=["standing"],
                compatible_presets=["breathe", "blink"], license=LIC)


def test_seed_registry_valid():
    assert R.ok(R.validate(R.load()))


def test_unverified_asset_is_not_saved(lib, tmp_path):
    root, reg = lib
    chk = [dict(name="identity", result="UNVERIFIED"), dict(name="opacity", result="PASS"), dict(name="style", result="PASS")]
    st, why = grow.add_asset(reg, meta(), {"front": img(tmp_path / "a.png", (200, 50, 50, 255))}, chk, root=root)
    assert st == "rejected" and "identity" in why and reg["assets"] == []


def test_add_dedupe_and_ids(lib, tmp_path):
    root, reg = lib
    a = img(tmp_path / "a.png", (200, 50, 50, 255))
    st, i1 = grow.add_asset(reg, meta(), {"front": a}, PASS3, root=root)
    assert st == "added" and i1 == "BOY_BASE_001"
    st, again = grow.add_asset(reg, meta(), {"front": a}, PASS3, root=root)
    assert st == "duplicate" and again == i1 and len(reg["assets"]) == 1
    st, i2 = grow.add_asset(reg, meta(), {"front": img(tmp_path / "b.png", (20, 90, 200, 255), 3)}, PASS3, root=root)
    assert i2 == "BOY_BASE_002"
    assert os.path.getsize(os.path.join(root, reg["assets"][0]["references"][0]["path"])) < R.MAX_FILE_BYTES
    assert R.ok(R.validate(reg, root=root))


def test_validator_catches_problems(lib, tmp_path):
    root, reg = lib
    grow.add_asset(reg, meta(), {"front": img(tmp_path / "a.png", (200, 50, 50, 255))}, PASS3, root=root)
    bad = copy.deepcopy(reg)
    bad["assets"][0]["references"][0]["path"] = "library/assets/nope.webp"
    assert any("missing file" in m for _, _, m in R.validate(bad, root=root))
    bad = copy.deepcopy(reg); bad["assets"].append(copy.deepcopy(bad["assets"][0]))
    assert any("duplicate id" in m for _, _, m in R.validate(bad, root=root))
    bad = copy.deepcopy(reg); bad["assets"][0]["quality"]["checks"][0]["result"] = "UNVERIFIED"
    assert any("approved but check 'identity'" in m for _, _, m in R.validate(bad, root=root))
    bad = copy.deepcopy(reg); v = copy.deepcopy(bad["assets"][0]); v.update(id="BOY_VAR_001", role="variant", parent_id="NOPE", references=[]); bad["assets"].append(v)
    assert any("missing parent" in m for _, _, m in R.validate(bad, root=root))
    bad = copy.deepcopy(reg); bad["assets"][0]["compatible_presets"] = ["object_bounce"]
    assert any("unknown animation preset" in m for _, _, m in R.validate(bad, root=root))


def test_tampered_file_detected(lib, tmp_path):
    root, reg = lib
    grow.add_asset(reg, meta(), {"front": img(tmp_path / "a.png", (200, 50, 50, 255))}, PASS3, root=root)
    p = os.path.join(root, reg["assets"][0]["references"][0]["path"]); open(p, "ab").write(b"x")
    assert any("sha256 mismatch" in m for _, _, m in R.validate(reg, root=root))


def test_selector_reuse_variant_new(lib, tmp_path):
    root, reg = lib
    grow.add_asset(reg, meta(clothing="red shirt"), {"front": img(tmp_path / "a.png", (200, 50, 50, 255))}, PASS3, root=root)
    exact = dict(category="boy", age_range="8-12", hair="black", skin="fair", clothing="red shirt")
    r = selector.select(reg, exact)
    assert r["action"] == "reuse" and r["asset_id"] == "BOY_BASE_001"
    partial = dict(category="boy", age_range="8-12", hair="curly red", skin="dark", clothing="blue kurta")
    r = selector.select(reg, partial)
    assert r["action"] == "variant" and r["base_id"] == "BOY_BASE_001" and "hair" in r["change"]
    r = selector.select(reg, dict(category="elephant"))
    assert r["action"] == "new"
    r = selector.select(reg, dict(category="boy", age_range="70+", hair="white", skin="tan", clothing="dhoti", body_type="thin", style="photo"))
    assert r["action"] == "new"          # genuinely different character: not forced to reuse


def test_candidate_never_selected(lib):
    root, reg = lib
    reg2 = R.load()
    assert selector.select(reg2, dict(category="boy"))["action"] == "new"   # seed assets are candidates until a reference is saved


def test_recent_use_triggers_variety_but_series_reuses(lib, tmp_path):
    root, reg = lib
    grow.add_asset(reg, meta(), {"front": img(tmp_path / "a.png", (200, 50, 50, 255))}, PASS3, root=root)
    grow.record_usage(reg, ["BOY_BASE_001"], "story_41", "v41")
    need = dict(category="boy", age_range="8-12", hair="black", skin="fair", clothing="red shirt")
    assert selector.select(reg, need, recent_stories=["story_41"])["action"] == "variant"
    assert selector.select(reg, need, recent_stories=["story_41"], series=True)["action"] == "reuse"
    assert selector.select(reg, need, recent_stories=["story_50"])["action"] == "reuse"


def test_usage_records_version(lib, tmp_path):
    root, reg = lib
    grow.add_asset(reg, meta(), {"front": img(tmp_path / "a.png", (200, 50, 50, 255))}, PASS3, root=root)
    grow.record_usage(reg, ["BOY_BASE_001"], "s1", "vid1")
    assert reg["assets"][0]["usage"][0]["asset_version"] == 1


def test_variant_request_and_distinctness():
    base = R.load()["assets"][0]
    req = variant.build_edit_request(base, {"hair": "long curly brown", "skin": "dark", "clothing": "green kurta"})
    assert "CHANGE ONLY" in req["prompt"] and "KEEP UNCHANGED" in req["prompt"] and "blink" in req["prompt"]
    assert any(c["name"] == "changed:hair" for c in req["criteria"])
    assert not variant.distinct_enough(base, {"clothing": "green", "skin": "dark"})
    assert variant.distinct_enough(base, {"hair": "long", "skin": "dark", "clothing": "green kurta"})
    with pytest.raises(ValueError):
        variant.build_edit_request(base, {})


def test_variant_does_not_overwrite_base(lib, tmp_path):
    root, reg = lib
    grow.add_asset(reg, meta(), {"front": img(tmp_path / "a.png", (200, 50, 50, 255))}, PASS3, root=root)
    before = copy.deepcopy(reg["assets"][0])
    st, vid = grow.add_asset(reg, meta(role="variant", parent="BOY_BASE_001"), {"front": img(tmp_path / "v.png", (30, 160, 60, 255), 5)}, PASS3, root=root)
    assert st == "added" and vid == "BOY_VAR_001" and reg["assets"][0] == before
