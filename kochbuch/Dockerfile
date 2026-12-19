FROM python:3.12-slim
WORKDIR /app
# Texterkennung ohne KI (2.2): Tesseract mit Deutsch und Englisch
RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-deu tesseract-ocr-eng \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# JavaScript-Laufzeit für yt-dlp (YouTube-Import, 2.1) – nur im Add-on/Docker-Image
RUN pip install --no-cache-dir deno
COPY app ./app
ENV KOCHBUCH_DATEN=/daten
VOLUME /daten
EXPOSE 8099
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8099"]
