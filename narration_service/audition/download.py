"""Download only weights/config to a private local directory, before inference."""
import os
from pathlib import Path

MODELS={
    "voxcpm2":("openbmb/VoxCPM2", None, ["*.json","*.safetensors","audiovae.pth","tokenization_voxcpm2.py"]),
    "pocket-hindi":("saryps-labs/pocket-tts-hindi","c09efe62d2b17c0848318104d8b88e20b83e32b8",["config.yaml","model.safetensors","tokenizer.model"]),
    "kitten-mini":("KittenML/kitten-tts-2-mini","8e89ae2a718ee4bb893c67d67657e520e6112faf",["config.json","vocab.json","kitten_tts_2_mini.onnx","voices_hi.npz","g2p/**"]),
    "indic-parler":("ai4bharat/indic-parler-tts",None,["*.json","*.safetensors","*.model","*.txt","*.tiktoken"]),
    "indicf5":("ai4bharat/IndicF5",None,["config.json","model.py","model.safetensors","f5_tts/**","checkpoints/**"]),
}

def download(name,target):
    from huggingface_hub import HfApi, snapshot_download
    repo,revision,files=MODELS[name]
    token=os.environ.pop("HF_TOKEN","") if name in {"indicf5","indic-parler"} else False
    api=HfApi()
    # Resolve main to an immutable revision before downloading, record provenance.
    rev=api.model_info(repo,revision=revision,token=token or False).sha
    if not rev or len(rev)!=40:
        raise ValueError("MODEL_REVISION_UNAVAILABLE")
    snapshot_download(repo_id=repo,revision=rev,local_dir=str(target),
        allow_patterns=files,token=token or False)
    if name=="indic-parler":
        import json
        encoder=json.loads((target/"config.json").read_text())["text_encoder"]["_name_or_path"]
        if not encoder.startswith(("google/","google-t5/")):
            raise ValueError("UNEXPECTED_DESCRIPTION_TOKENIZER")
        tokenizer_rev=api.model_info(encoder,token=False).sha
        snapshot_download(repo_id=encoder,revision=tokenizer_rev,local_dir=str(target/"description-tokenizer"),
            allow_patterns=["*.json","*.model","*.txt"],token=False)
    if name=="pocket-hindi":
        import yaml
        config=yaml.safe_load((target/"config.yaml").read_text(encoding="utf-8"))
        config["weights_path"]=str((target/"model.safetensors").resolve())
        config["weights_path_without_voice_cloning"]=config["weights_path"]
        config["flow_lm"]["lookup_table"]["tokenizer_path"]=str((target/"tokenizer.model").resolve())
        (target/"config.local.yaml").write_text(yaml.safe_dump(config),encoding="utf-8")
    (target/"revision.txt").write_text(rev,encoding="ascii")
    print(f"{name}: downloaded immutable snapshot {rev}")
