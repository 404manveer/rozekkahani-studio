FROM python:3.11-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends espeak-ng libsndfile1 libgomp1 && rm -rf /var/lib/apt/lists/*
RUN python -m pip install --no-cache-dir torch==2.8.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cpu
RUN python -m pip install --no-cache-dir kokoro==0.9.4 soundfile 'misaki[en]' 'transformers<5'
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=4 MKL_NUM_THREADS=4
WORKDIR /app
COPY kokoro_child_audition.py kitten_audio_quality.py /app/narration_service/
ENTRYPOINT ["python","-m","narration_service.kokoro_child_audition"]
