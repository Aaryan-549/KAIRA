FROM python:3.10-slim
WORKDIR /app
COPY . /app

RUN apt-get update && apt-get install -y \
    build-essential \
    portaudio19-dev \
    ffmpeg \
    flac \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir \
    fastapi \
    uvicorn \
    SpeechRecognition \
    pyaudio \
    python-multipart \
    pydub

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8004"]