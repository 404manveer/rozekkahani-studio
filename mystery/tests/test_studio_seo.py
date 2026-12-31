"""Private metadata uses the saved slot/genre and part, never an AI or a weekday guess."""
import json
import pytest
from mystery import studio_seo as S, studio_rules as R
from seo import words


@pytest.mark.parametrize("genre", list(R.TYPES))
def test_private_seo_uses_actual_genre_and_series(genre):
    script = dict(genre=genre, title="कहानी का शीर्षक", series_title="कहानी का शीर्षक",
                  series=dict(part=2, of=3), shots=[dict(narration="शब्द का शीर्षक।")]*6)
    st = S.context(script, R.TYPES[genre]["slot"])
    assert st["group"] == S.GROUPS.get(genre, genre)
    assert st["kind"] == R.TYPES[genre]["slot"]
    assert (st["part"], st["of"]) == (2,3)
    assert len(st["open"])+len(st["end"]) == 6  # no second spoken hook


def test_private_seo_build_has_no_ai_and_cover_failure_is_safe(monkeypatch,tmp_path):
    script=dict(genre="emotional", title="कहानी का शीर्षक", series=dict(part=1,of=1),
                shots=[dict(narration="कहानी का शीर्षक।")]*6)
    path=tmp_path/"source.json"
    path.write_text(json.dumps(script,ensure_ascii=False))
    def forbidden(*args,**kwargs):
        raise AssertionError("no model call allowed")
    monkeypatch.setattr(words,"ask",forbidden)
    result=S.run("morning",path,tmp_path/"no-video.mp4",tmp_path)
    assert not words.check(result)
    assert result["by"]=="own idea"
    assert set(("youtube","facebook","instagram"))<=set(result)
    assert (tmp_path/"seo.json").exists() and (tmp_path/"seo_preview.txt").exists()
