FROM python:3.12-alpine

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py /app/app.py
COPY static /app/static
COPY templates /app/templates

EXPOSE 5002

CMD ["sh", "-c", "exec gunicorn app:app --threads 3 --bind 0.0.0.0:${PORT:-5002}"]
