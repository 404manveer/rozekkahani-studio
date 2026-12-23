# Asset validation (all executable: assetlib.registry.validate, run in CI and tests)
Fails on: duplicate id, bad schema, variant without valid base parent, missing/changed reference file (sha256), file > 400 KB, duplicate image, unknown animation preset, approved without PASS identity/opacity/style, approved without commercial-use confirmation, budget exceeded.
Semantic checks (identity vs base, requested change really visible, narration-to-image) use Gemini vision via director/validate_images.py; when vision is unavailable the result is UNVERIFIED and the asset is NOT saved.
