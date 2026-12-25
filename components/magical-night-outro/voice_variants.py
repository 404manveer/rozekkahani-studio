#!/usr/bin/env python3
"""Render the closing line with several spellings of 'follow' so the owner can pick the right sound. Run from repo root: python3 voice_variants.py engine out"""
import sys, os, json; eng, out = os.path.abspath(sys.argv[1]), sys.argv[2]; sys.path.insert(0, eng); os.makedirs(out, exist_ok=True)
from pipeline import tts
V = {"1": "फॉलो", "2": "फोलो", "3": "फ़ॉलो", "4": "फ़ोलो", "5": "फ़ॉलोव", "6": "follow", "7": "फ़ालो"}
for k, w in V.items():
    text = f"लाइक और {w} कर लीजिए, कल मिलते हैं, रोज़ एक कहानी में।"
    tts.kokoro(text, f"{out}/v{k}.wav", voice="hf_alpha", speed=0.95, lang="hi"); print(k, text, flush=True)
json.dump(V, open(f"{out}/variants.json", "w"), ensure_ascii=False)
