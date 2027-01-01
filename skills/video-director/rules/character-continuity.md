# Character continuity registry (continuity-state.schema.json)
- Immutable anchors: face, hair, proportions, colours, base clothing. Mutable state: footwear changes, emotion, held objects, injuries.
- State changes are tied to a shot: 'Rohan.footwear: from shot 3 barefoot'.
- Every shot's characters get the registry state; the plan gate checks identity text is copied exactly.
- Anatomy is critical: check extra/fused/duplicated limbs and accidental head/hair clipping on the source and sampled rendered frames; uncertainty is UNVERIFIED, not PASS.
