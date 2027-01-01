"""Fetch only the fixed multilingual v2 weights, no story data or inference API."""
from pathlib import Path
from huggingface_hub import snapshot_download

REVISION = "5bb1f6ee58e50c3b8d408bc82a6d3740c2db6e18"
FILES = ["ve.pt", "t3_mtl23ls_v2.safetensors", "s3gen.pt",
         "grapheme_mtl_merged_expanded_v1.json", "conds.pt", "Cangjie5_TC.json"]

def download(offline=False):
    return Path(snapshot_download(repo_id="ResembleAI/chatterbox", revision=REVISION,
                  allow_patterns=FILES, token=False, local_files_only=offline))

if __name__ == "__main__":
    download()
