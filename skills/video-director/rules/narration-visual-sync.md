# Narration <-> visual
- For every narration line the plan lists: what happens, who, where, which objects (with counts), action, emotion, focus.
- director/lexicon.json maps words in the narration to what the picture must show (footprints -> paw prints, thread -> a thread ...). The plan gate fails if the picture prompt does not ask for it.
- Measure real narration length (Kokoro) before fixing shot lengths. Visual change every 2-4 s where natural.
- Extend lexicon.json whenever a new mismatch is found, and add a test.
- Private morning experiment: never add a long mandatory pause at every image cut; retain natural speech pauses. Use measured timing and preserve words. Connected paragraph audio plus alignment remains the target.

- Private narration cleanup uses mild spectral noise reduction and bounded attenuation of pauses before visual timing; never shorten approved speech to remove noise. Preserve the raw private checkpoint and use actual cleaned audio for ASR. Ambiguous endings require listening; no automatic cut. Emotional delivery is reviewed by the owner, not proved by punctuation or ASR.
