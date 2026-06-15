FROM python:3.11-slim

RUN apt-get update \
  && apt-get install -y --no-install-recommends espeak-ng libespeak-ng1 libsndfile1 curl \
  && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN mkdir -p voice \
  && curl -L "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/joe/medium/en_US-joe-medium.onnx?download=true" \
    -o voice/en_US-joe-medium.onnx

ENV PORT=8000
EXPOSE 8000

CMD ["sh", "-c", "uvicorn server:app --host 0.0.0.0 --port ${PORT:-8000}"]
