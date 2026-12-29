# CLAUDE.md
Follow AGENTS.md. In short: use the Video Director skill (`skills/video-director/`), keep rules enforced in code, test with `python -m pytest tests -q`,
inspect real rendered frames (run qa_video.py and look at its pictures; they are not published to the repo) before saying a video is good, and mark anything you could not verify as UNVERIFIED.
Owner preferences: plain simple words, step by step, change only what was asked, free services only, no paid backup unless approved.
Branding (permanent, owner-approved 2026-12-25): the ending of every Reel is `components/magical-night-outro` (real profile picture, only "Dadi Ki Kahani" on screen, spoken closing line, no whoosh, no subtitles). Read its BRANDING.md before touching anything about endings; never regenerate it with Gemini; run `python components/magical-night-outro/validate.py` and the tests after any change.
