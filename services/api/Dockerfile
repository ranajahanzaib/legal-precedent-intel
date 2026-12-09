FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN pip install --no-cache-dir uv && uv sync --no-dev --frozen --no-install-project
COPY precedent ./precedent
COPY services ./services
RUN uv sync --no-dev --frozen
USER 10001:10001
EXPOSE 8000
CMD ["/app/.venv/bin/uvicorn", "services.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
