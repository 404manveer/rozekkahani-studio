# Quality assurance
- Gate 1 plan (validate_plan), Gate 2 pictures (validate_images), Gate 3 before render (rig audit), Gate 4 real video (qa_video: frames, motion measured against camera, opacity, closing card, sound).
- Every result: PASS (verified) / FAIL (confirmed defect) / UNVERIFIED (tools cannot confirm).
- Config is not proof: 'tail_wag: true' proves nothing; qa_video measures motion in the rendered frames.
- Critical UNVERIFIED -> mark 'human review required' in the Telegram preview. FAIL on a mandatory check -> do not offer Post.

- For the private anchored profile, measure actual character-position stability across the shot, not a minimum whole-body motion threshold. Report blink and secondary motion UNVERIFIED until directly observed; retain all other checks.

- Private voice audition: validate raw speech for repeated flattened peaks (also below full scale) and read back encoded headroom and length. A valid WAV and good signal metrics do not certify intelligibility, timbre or naturalness. Those remain UNVERIFIED until listening.
