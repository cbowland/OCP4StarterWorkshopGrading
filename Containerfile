FROM quay.io/hummingbird/python:3.12-builder AS builder

WORKDIR /app

COPY requirements.txt .
RUN python3 -m pip install --no-cache-dir --target=/tmp/install -r requirements.txt

FROM quay.io/hummingbird/python:3.12

COPY --from=builder /tmp/install /usr/local/lib/python3.12/site-packages/

WORKDIR /app
COPY app/ ./app/

EXPOSE 8080

CMD ["python3", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]
