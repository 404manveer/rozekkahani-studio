"""Bounded signal-level checks for private auditions, not a naturalness detector."""
import math
import wave

TARGET = 10 ** (-3 / 20)
SAMPLE_RATE = 48000

def audit_samples(samples, rate=SAMPLE_RATE):
    """Reject obvious saturation, invalid or silent audio before attenuation.
    Repeated flat peaks below full scale can be audible even when peak meters pass.
    No equalization, compression, resampling or waveform repair is performed.
    """
    n = len(samples)
    if rate != SAMPLE_RATE or not rate * .4 <= n <= rate * 30:
        raise ValueError("AGE_INVALID_WAVE")
    peak = max(abs(float(min(samples))), abs(float(max(samples))))
    if not math.isfinite(peak) or peak < .01 or peak >= 8:
        raise ValueError("AGE_RAW_PEAK_UNSAFE")
    rails = {}
    last = None
    run = 0
    power = 0.0
    max_step = 0.0
    near_full = 0
    def finish(value, length):
        if value is not None and abs(value) >= .45 * peak and length >= 3:
            count, repetitions = rails.get(value, (0, 0))
            if length >= 12 or (count+length >= 12 and repetitions+1 >= 2):
                raise ValueError("AGE_FLAT_PEAKS")
            rails[value] = (count+length, repetitions+1)
    for v in samples:
        v = float(v)
        if not math.isfinite(v):
            raise ValueError("AGE_INVALID_WAVE")
        power += v*v
        near_full += abs(v) >= .999
        if last is not None:
            max_step = max(max_step, abs(v-last))
        if v == last:
            run += 1
        else:
            finish(last, run)
            last, run = v, 1
    finish(last, run)
    rms = math.sqrt(power/n)
    if rms < .001:
        raise ValueError("AGE_SILENT")
    # A rare unconstrained peak is harmless if it is not flattened. Hold a
    # cluster of near-full-scale samples rather than attempting to repair it.
    if near_full/n > .001:
        raise ValueError("AGE_NEAR_FULL_SCALE")
    return dict(samples=n, peak=round(peak,6), rms=round(rms,6),
                max_adjacent_step=round(max_step,6), near_full_scale=near_full)

def validate_pcm(path, expected_samples):
    """Read back the actual 24-bit delivery bytes and enforce headroom."""
    with wave.open(str(path),"rb") as w:
        if (w.getnchannels(),w.getsampwidth(),w.getframerate()) != (1,3,SAMPLE_RATE):
            raise ValueError("AGE_PCM_FORMAT")
        n=w.getnframes()
        if n!=expected_samples:
            raise ValueError("AGE_PCM_LENGTH")
        data=w.readframes(n)
    if len(data)!=n*3: raise ValueError("AGE_PCM_LENGTH")
    allowable=math.ceil(TARGET*8388608)+1
    max_value=max(abs(int.from_bytes(data[i:i+3],"little",signed=True)) for i in range(0,len(data),3))
    if max_value>allowable: raise ValueError("AGE_PCM_HEADROOM")
    return {"samples":n,"peak":round(max_value/8388608,6)}
