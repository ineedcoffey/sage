FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30"
COPY app.py ./
RUN useradd --uid 10001 sage
USER sage
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "9200"]
