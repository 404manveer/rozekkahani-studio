# Picture prompts (Cloudflare Workers AI now; Gemini image models are over quota on the free key)
- Copy each character's description word for word in every shot they appear in (identity drift check).
- State counts and states explicitly: 'a single brown shoe', 'with an empty space beside it'.
- Never ask for a missing/absent thing on a character.
- End every prompt: style line, palette line, 'No text, letters, logos or watermarks'.
- After drawing, a vision check (validate_images) compares each picture with its acceptance criteria. FAIL -> redraw only that picture with a MUST FIX prompt. At most 2 rounds, 4 redraws per story.
- If no vision model answers, the check is UNVERIFIED (never PASS) and the owner is told.
