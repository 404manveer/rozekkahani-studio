"""Lazy adapters. All weights local at synthesis; no paid endpoints."""
from pathlib import Path
from .contracts import PERSONA, STYLES

class VoxCPM:
    name="voxcpm2"
    reference_mode="design"
    style_control=True
    def __init__(self, model_path: Path, device: str):
        from voxcpm import VoxCPM as Model
        self.model=Model.from_pretrained(str(model_path), device=device, load_denoiser=False,
            local_files_only=True, optimize=False)

    def synthesize(self,sample,output,reference):
        import soundfile as sf
        import torch
        torch.manual_seed(42)
        direction=PERSONA if reference is None else STYLES[sample.style]
        kwargs={} if reference is None else {"reference_wav_path":str(reference.wav)}
        wav=self.model.generate(text=f"({direction}){sample.text}",cfg_value=2.0,
            inference_timesteps=10,retry_badcase=False, max_len=2048,**kwargs)
        sf.write(str(output),wav,self.model.tts_model.sample_rate,subtype="PCM_16")

class PocketHindi:
    name="pocket-hindi"
    reference_mode="clone"
    style_control=False
    def __init__(self, model_path: Path, device: str):
        from pocket_tts import TTSModel
        # CPU-first, including when a CUDA-capable PC is available.
        self.model=TTSModel.load_model(config=str(model_path/"config.local.yaml"))
        self.state=None

    def synthesize(self,sample,output,reference):
        import soundfile as sf
        if reference is None:
            raise ValueError("NEW_REFERENCE_REQUIRED")
        if self.state is None:
            self.state=self.model.get_state_for_audio_prompt(str(reference.wav))
        wav=self.model.generate_audio(self.state,sample.text)
        sf.write(str(output),wav.detach().cpu().numpy(),self.model.sample_rate,subtype="PCM_16")

class IndicF5:
    name="indicf5"
    reference_mode="clone"
    style_control=False
    def __init__(self, model_path: Path, device: str):
        from transformers import AutoModel
        self.model=AutoModel.from_pretrained(str(model_path),trust_remote_code=True,
            local_files_only=True).to(device).eval()

    def synthesize(self,sample,output,reference):
        import numpy as np
        import soundfile as sf
        import torch
        if reference is None:
            raise ValueError("NEW_REFERENCE_REQUIRED")
        with torch.inference_mode():
            audio=self.model(sample.text,ref_audio_path=str(reference.wav),ref_text=reference.text)
        if hasattr(audio,"detach"):
            audio=audio.detach().cpu().numpy()
        audio=np.asarray(audio)
        if audio.dtype==np.int16:
            audio=audio.astype(np.float32)/32768.0
        sf.write(str(output),audio,24000,subtype="PCM_16")

class KittenMini:
    name="kitten-mini"
    reference_mode="preset"
    style_control=False
    voice="Priya"
    def __init__(self, model_path: Path, device: str):
        from kittenml import KittenTTS
        self.model=KittenTTS(str(model_path),backend="onnx",device="cpu",weights="int8")

    def synthesize(self,sample,output,reference):
        self.synthesize_at(sample,output,0.90)

    def synthesize_at(self,sample,output,speed):
        """Native Kitten Mini speed control, bounded for the casting experiment."""
        import soundfile as sf
        if not 0.85 <= speed <= 0.95:
            raise ValueError("UNSAFE_NARRATION_SPEED")
        wav=self.model.generate(sample.text,language="hi",voice=self.voice,speed=speed)
        sf.write(str(output),wav,24000,subtype="PCM_16")

class KittenAnanya(KittenMini):
    name="kitten-mini-ananya"
    voice="Ananya"

class IndicParler:
    name="indic-parler"
    reference_mode="preset"
    style_control=True
    def __init__(self, model_path: Path, device: str):
        from parler_tts import ParlerTTSForConditionalGeneration
        from transformers import AutoTokenizer
        self.device=device
        self.model=ParlerTTSForConditionalGeneration.from_pretrained(str(model_path),local_files_only=True).to(device).eval()
        self.tokenizer=AutoTokenizer.from_pretrained(str(model_path),local_files_only=True)
        self.description=AutoTokenizer.from_pretrained(str(model_path/"description-tokenizer"),local_files_only=True)

    def synthesize(self,sample,output,reference):
        import torch
        import soundfile as sf
        torch.manual_seed(42)
        prompt=self.tokenizer(sample.text,return_tensors="pt").to(self.device)
        desc=self.description("Divya speaks Hindi, warmly, with a measured pace, clear close microphone and no background noise. "+STYLES[sample.style],return_tensors="pt").to(self.device)
        with torch.inference_mode():
            wav=self.model.generate(input_ids=desc.input_ids,attention_mask=desc.attention_mask,
                prompt_input_ids=prompt.input_ids,prompt_attention_mask=prompt.attention_mask)
        sf.write(str(output),wav.cpu().numpy().squeeze(),self.model.config.sampling_rate,subtype="PCM_16")

BACKENDS={cls.name:cls for cls in (VoxCPM,KittenMini,KittenAnanya,PocketHindi,IndicF5,IndicParler)}
