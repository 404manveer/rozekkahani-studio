"""cover choice for evening reels, and the search for the old page name."""
import importlib.util, io, json, os, sys, urllib.request, urllib.parse
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def load(n, mp=None):
    if mp: mp.setenv("FB_PAGE_ID", "9"); mp.setenv("FB_PAGE_TOKEN", "SECRET")
    s = importlib.util.spec_from_file_location(n, f"{ROOT}/scripts/{n}.py"); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
STORY = {"cast": {"r": {"type": "man"}, "t": {"type": "ghost_child"}}, "shots": [{"scene": {"actors": [{"name": n} for n in w]}} for w in (["r"], ["t", "r"], ["t"], ["t"])]}
TL = [dict(n=1, t0=0, t1=10), dict(n=2, t0=10, t1=20), dict(n=3, t0=20, t1=30, scare=25), dict(n=4, t0=30, t1=40)]
def test_cover_is_a_ghost_shot_but_never_the_scare():
    c = load("cover"); g, p = c.shot_times(STORY, TL); fr = [(t, 60 if t != 24 else 99, 20) for t in range(41)]; assert 13 <= c.choose(fr, g, p, 40)[0] <= 17
def test_cover_without_story_and_all_black():
    c = load("cover"); assert c.choose([(0, 3, 1), (5, 50, 20), (39, 200, 90)], [], [], 40)[0] == 5 and c.choose([(t, 4, 1) for t in range(41)], [], [], 40) is None
def test_clean_words(monkeypatch):
    f = load("clean_old_name", monkeypatch).clean
    assert f("हँसी 😂\n#RozEkKahani #Funny") == "हँसी 😂\n#DadiKiKahani #Funny" and f("a #DadiKiKahani #rozekkahani #x") == "a #DadiKiKahani #x" and f("Follow Roz Ek Kahani!") == "Follow Dadi Ki Kahani!" and f("रोज़ एक कहानी में") == "दादी की कहानी में"
    for same in ("रोज़ एक नया दिन", "हर दिन एक नई कहानी", "Dadi Ki Kahani  #DadiKiKahani  ok", "#RozEkKahaniyan" [:4]): assert f(same) == same
def fake(monkeypatch, tmp_path, *args):
    m_path = f"{ROOT}/scripts/clean_old_name.py"; db = {"1": "A #RozEkKahani", "2": "B #DadiKiKahani", "9_1": "A #RozEkKahani", "9_3": "C Roz Ek Kahani"}; log = []
    def op(req, timeout=0):
        u = urllib.parse.urlparse(req.full_url); p = u.path.split("/v26.0/")[1]
        if req.get_method() == "POST": q = dict(urllib.parse.parse_qsl(req.data.decode())); log.append(p); db[p] = q.get("description") or q.get("message"); d = {"success": True}
        elif p == "9": d = {"name": "Dadi ki Kahani"}
        elif p == "9/video_reels" or (p == "9/videos" and "description" in u.query): d = {"data": [{"id": i, "description": db[i]} for i in "12"]}
        elif p == "9/published_posts": d = {"data": [{"id": i, "message": db[i]} for i in ("9_1", "9_3")]}
        elif p in db: d = {"id": p, "description": db[p], "message": db[p]}
        else: d = {"data": []}
        return io.BytesIO(json.dumps(d).encode())
    monkeypatch.chdir(tmp_path); monkeypatch.setenv("FB_PAGE_ID", "9"); monkeypatch.setenv("FB_PAGE_TOKEN", "SECRET"); monkeypatch.setattr(urllib.request, "urlopen", op); monkeypatch.setattr(sys, "argv", ["x", *args]); import runpy
    try: runpy.run_path(m_path, run_name="__main__")
    except SystemExit as e: return e.code or 0, log, db, open("out/clean_result.txt").read()
def test_list_changes_nothing(monkeypatch, tmp_path, capsys): c, l, d, r = fake(monkeypatch, tmp_path); assert c == 0 and not l and "found it in 2" in r and "SECRET" not in capsys.readouterr().out
def test_apply(monkeypatch, tmp_path): c, l, d, r = fake(monkeypatch, tmp_path, "--apply"); assert c == 0 and l == ["1", "9_3"] and d["1"] == "A #DadiKiKahani" and d["9_3"] == "C Dadi Ki Kahani" and d["2"] == "B #DadiKiKahani"
