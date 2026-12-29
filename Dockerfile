FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app

COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir .

COPY web ./web
COPY data ./data

RUN useradd --create-home app && mkdir .data && chown app .data
USER app
EXPOSE 8000
CMD ["uvicorn", "--factory", "copilot.api.app:create_app", "--host", "0.0.0.0", "--port", "8000"]
