FROM python:3.13-slim

WORKDIR /app
COPY requirements-render.txt ./
RUN pip install --no-cache-dir -r requirements-render.txt
COPY src ./src
COPY configs ./configs
COPY docs ./docs
COPY scripts ./scripts

EXPOSE 8001
CMD ["python", "-m", "uvicorn", "src.api_fastapi.app:app", "--host", "0.0.0.0", "--port", "8001"]
