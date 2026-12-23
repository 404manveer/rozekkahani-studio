# Asset storage (checked 2026-12-23)
- GitHub Free: Git LFS gives 10 GiB storage + 10 GiB/month bandwidth; Actions downloads count against bandwidth (source: docs.github.com, billing for Git LFS). Not unlimited.
- Decision: plain Git for registry/schemas/rigs (tiny) and WebP references <= 400 KB each, total budget 150 MB. At the budget the validator FAILs and we switch to LFS or release assets (still free).
- Never commit: failed attempts, intermediate renders, duplicate images, videos. Dedupe by sha256. New version = new folder `v2`, old versions kept for reproducing videos.
