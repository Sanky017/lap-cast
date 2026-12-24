FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    LAPCAST_API_BASE_URL=https://api.openf1.org/v1
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN python -m pip install --no-cache-dir --upgrade pip \
    && python -m pip install --no-cache-dir ".[serve]"
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "lapcast.api:app", "--host", "0.0.0.0", "--port", "8000"]
