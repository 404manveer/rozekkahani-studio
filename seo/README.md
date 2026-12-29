# SEO engine
Makes for every finished reel, free of charge: a catchy Hindi title, description, hashtags and search tags for YouTube, captions for Instagram and Facebook, and one cover picture with 2-4 big Hindi words.

**Flow:** video job → `python3 -m seo.make evening|morning STORY VIDEO out [TIMELINE]` → `out/seo.json`, `out/cover.jpg` → the owner sees both in Telegram → `scripts/post_*.py` use them.

| File | Does |
|---|---|
| `rules.json` | limits of the platforms, search words, hashtags per kind of story, forbidden words. Change words here, not in code |
| `words.py` | asks the free Gemini once for ideas, checks every idea, gives points, builds the texts. Without Gemini it uses the best lines of the story itself |
| `cover.py` | finds the best moment of the film, keeps faces free, writes the words, `भाग 2` badge for serials |
| `make.py` | the command. Its log never shows a title or a story line (public repo) |
| `../scripts/seo_pack.py` | gives the pack to the posting scripts, or nothing |
| `../scripts/publish_cover.sh` | puts the cover on the branch `reel-covers` at the moment of posting: Instagram takes covers only from a public address |

**Switch:** repo variable `SEO_ENGINE` = `off` → everything as before. No variable = on.

**A reel is never stopped by this engine.** No AI → own ideas. No pack → old title and caption. Cover refused → platform's own picture and a note in Telegram.

## A title is refused when it
gives away the end or a later part · is not about the story · claims something untrue ("सच्ची घटना", "viral") · asks for likes or shares · is harsh (blood, dead bodies) · contains the old page name, a link or English words · is too long.

## Platform facts (official pages, 29 Dec 2026)
- YouTube: title 100 signs, tags 500 signs together (a tag with a space counts 2 more), up to 3 description hashtags are shown at the title, over 60 hashtags = all ignored. `thumbnails.set` works for Shorts only after processing has finished, is cropped to 9:16, and costs about 50 quota units.
  developers.google.com/youtube/v3/docs/videos · developers.google.com/youtube/data/reference/rest/v3/thumbnails/set · support.google.com/youtube/answer/6390658
- Instagram: at most 5 hashtags (since December 2025; from news reports of Instagram's own post), `cover_url` must be public and wins over `thumb_offset`, JPEG up to 8 MB.
- Facebook: `POST /{video-id}/thumbnails` with `is_preferred=true`, up to 10 MB. Meta's page does not mention Reels.

## Our judgement, not a fact
The points (0-10), the search words and the look of the cover are our experience-based choice. We have no search numbers. Whether they bring more views is only known after some weeks of comparing results.

## Not verified yet (needs a real post)
YouTube accepting the cover (the channel must be verified by phone) · Facebook accepting it for a Reel with our token · Instagram accepting `cover_url` together with the direct upload · quality of real Gemini ideas.

Font: Baloo 2, SIL Open Font License (`fonts/OFL.txt`). Tests: `python -m pytest tests/test_seo.py -q`
