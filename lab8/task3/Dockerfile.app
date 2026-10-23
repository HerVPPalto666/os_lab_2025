FROM python:3.11-slim

WORKDIR /app
COPY app/hybrid_storage.py /app/hybrid_storage.py

ENV HOT_PATH=/data/hot
ENV WARM_PATH=/data/warm
ENV COLD_PATH=/data/cold

CMD ["python", "-u", "hybrid_storage.py"]
