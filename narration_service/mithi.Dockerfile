FROM python:3.11-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends libsndfile1 libgomp1 && rm -rf /var/lib/apt/lists/*
RUN python -m pip install --no-cache-dir torch==2.8.0 --index-url https://download.pytorch.org/whl/cpu
RUN python -m pip install --no-cache-dir 'transformers>=5,<6' safetensors sentencepiece numpy soundfile 'misaki[en]' espeakng-loader phonemizer-fork 'spacy>=3.8' num2words && python -m spacy download en_core_web_sm
ENV HOME=/tmp HF_HOME=/tmp/huggingface HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 OMP_NUM_THREADS=4 MKL_NUM_THREADS=4 PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY mithi_character_audition.py /app/mithi_character_audition.py
ENTRYPOINT ["python", "/app/mithi_character_audition.py"]
