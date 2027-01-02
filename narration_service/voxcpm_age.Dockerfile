FROM python:3.11-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends libsndfile1 libgomp1 ffmpeg && rm -rf /var/lib/apt/lists/*
RUN python -m pip install --no-cache-dir torch==2.8.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cpu
RUN python -m pip install --no-cache-dir voxcpm==2.0.3 soundfile
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY voxcpm_age_audition.py voxcpm_waveform.py /app/narration_service/
ENTRYPOINT ["python","-m","narration_service.voxcpm_age_audition"]
