---
name: character-asset-manager
description: Decides for each story whether to reuse an approved character, make a variant of a base, or create a new base; saves only verified assets; keeps the registry valid. Load before choosing characters, editing library/registry.json or storing any reference image.
license: MIT
---
# Character Asset Manager (Dadi Ki Kahani)
Code lives in `assetlib/` and is enforced by tests. Registry: `library/registry.json` (schema `library/schemas/asset.schema.json`).

## Decision (assetlib.selector.select)
1. Only `approved` characters are candidates. A `candidate` (no verified reference image) is never reused.
2. Exact match and not used in the last stories -> **reuse**. Exact but used recently and not a series -> **variant** (variety).
3. Same category, partial match (>= 55%) -> **variant** of the base. Never overwrite the base.
4. Otherwise -> **new base**. Never force reuse when the story needs a different character.

## Variant (assetlib.variant)
Pass the base reference image plus: CHANGE ONLY / KEEP UNCHANGED / ANIMATION READY. At least 3 changed attributes, one of them structural (hair, face, body type, height, age, eyes, distinguishing). A recolour is not a new character.

## Saving (assetlib.grow.add_asset)
Saved only if identity, opacity and style are PASS with evidence. UNVERIFIED or FAIL -> not saved. Duplicate image (sha256) -> reuse the existing id. Images stored as WebP <= 400 KB each, library budget 150 MB in plain Git (then Git LFS, see rules/asset-storage.md).
Every video records the asset id + version (`record_usage`) so it can be reproduced.

## Rules index
rules/character-reuse.md · character-variation.md · asset-storage.md · asset-validation.md
Related: skills/video-director (continuity registry, animation presets, QA).
