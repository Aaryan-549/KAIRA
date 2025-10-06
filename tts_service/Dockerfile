FROM python:3.10-slim
WORKDIR /app
COPY . /app

RUN apt-get update && apt-get install -y \
    espeak ffmpeg libespeak1 \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir fastapi uvicorn gTTS
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8005"]