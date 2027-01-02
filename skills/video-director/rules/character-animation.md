# Character animation (presets/animation-registry.json, character-movements.json)
- Preserve the approved Test 3B technique (cut-out layers, rig points, solid heads, 3D scene).
- Choose presets from the character's STATE: happy -> breathe+blink+tail_wag+ear_flick; asleep -> sleep_breath only; curious -> head_turn.
- Never animate every part all the time. No floating feet, no see-through characters, no water-like faces.
- A preset only counts if its rig points exist. Rig missing -> QA FAIL, not silent. Animals: Gemini rig, else heuristic rig, else camera only (and the report says so).
- Objects are never animated without story_reason.

- Private morning dialogue `anchored-v1`: lock character position, camera and whole-body transforms; use only existing eye rigs. Hair/clothing motion is permitted later only on a separately identified local region, never by moving the entire character. No automatic bounce, slide, sway or particles. This is an owner-review experiment, not a production preset change.
