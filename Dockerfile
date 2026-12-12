FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    AE_USE_SYNTHETIC_DEMO=0

WORKDIR /app
COPY ai_service/requirements.txt ai_service/requirements.txt
RUN pip install --no-cache-dir -r ai_service/requirements.txt \
    && groupadd --gid 10001 ae \
    && useradd --uid 10001 --gid ae --no-create-home ae \
    && install -d -o ae -g ae .local_data .local_chroma

COPY ai_service/ ai_service/
COPY data_science/ data_science/
COPY knowledge_base/ knowledge_base/
COPY models/ models/

USER ae
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=20s \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).close()"]
CMD ["python", "-m", "uvicorn", "ai_service.main:app", "--host", "0.0.0.0", "--port", "8000"]
