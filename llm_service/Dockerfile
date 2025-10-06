FROM python:3.10-slim

WORKDIR /app

COPY . /app

RUN apt-get update && apt-get install -y \
    build-essential \
    libffi-dev \
    libssl-dev \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir fastapi uvicorn requests python-dotenv telethon google-genai

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8001"]