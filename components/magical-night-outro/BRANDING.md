# magical-night-outro: permanent closing card of "Dadi Ki Kahani" (approved 2026-12-25 by the owner)

Every Reel ends with this card. It is the visual signature of the channel. Do not change it without the owner's approval.

## Look
- Dark midnight-blue gradient sky, subtle golden stars, a few slow golden particles (seeded, so every render is identical).
- The REAL Facebook page profile picture (`profile.png`) in the centre, round, never stretched, with a soft warm golden glow that breathes slowly.
- Page name "Dadi Ki Kahani" (English, golden) directly below it. This is the ONLY text on the card.
- Calm, minimal, cinematic bedtime feel. No flashing, no hard zoom, no heavy particles.

## Motion
- Story's last scene cross-fades (0.9 s) into the night sky. Picture fades in with a small scale-up, then the name fades in.
- Stars twinkle slowly, particles drift up, glow breathes. Smooth fade-out at the very end.

## Sound
- Only the spoken line (Kokoro voice hf_alpha, speed 0.95): "लाइक और फ़ॉलो कर लीजिए, कल मिलते हैं, दादी की कहानी में।" (spelling फ़ॉलो chosen by the owner, because फॉलो is read as "fallow").
- No whoosh, no sound effects, no music (the owner said music only if appropriate; none for now).
- The card lasts: 1.7 s lead + length of the real narration + 1.5 s tail, so the voice is never cut off.

## Never
- No "Like and Follow", "Subscribe", "कल फिर मिलते हैं।" or any promotional text on the screen. No subtitles of the closing narration.
- Never generate this card with Gemini per Reel. It is drawn by code from `profile.png`, `name.png` and `config.json`.
- Do not stretch, crop differently, recolour or filter the profile picture.

## Files
`config.json` (all settings) · `magical_night_outro.py` (HTML/GSAP timeline) · `render_preview.py` (render with real narration) · `append_outro.py` (cross-fade after the story) · `validate.py` (static checks) · `narration.txt` · `profile.png` · `name.png`.
QA of the real video: `qa_video.py` (closing-card section).
YouTube version (subscribe line) is not built; it would be a separate component.
