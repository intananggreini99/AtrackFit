# Layanan Python kecil: simulator sensor (MQTT) dan ingest MQTT -> TimescaleDB
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY simulator.py ingest.py ./
RUN useradd -u 1000 -m atrackfit
USER atrackfit
CMD ["python", "ingest.py"]
