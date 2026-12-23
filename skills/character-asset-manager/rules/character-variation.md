# Character variation
- A variant has its own id, references, metadata, quality report and `parent_id`. The base is never changed.
- Vary face, hair shape, body type, height, age look, clothing, footwear, accessories, distinguishing marks — not only colours (`variant.distinct_enough`).
- Gemini image editing with the base reference: change only what is listed, keep the rest, keep the character animation-ready (eyes separate for blink, ears/tail readable).
- If body geometry changed, rig points/masks must be re-validated; never reuse a rig blindly.
