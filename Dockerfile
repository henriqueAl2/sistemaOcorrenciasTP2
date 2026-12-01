FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY sistemaOcorrencias/ ./sistemaOcorrencias/
WORKDIR /app/sistemaOcorrencias

EXPOSE 8001
CMD ["gunicorn", "--workers", "2", "--bind", "0.0.0.0:8001", "--access-logfile", "-", "--error-logfile", "-", "app:app"]
