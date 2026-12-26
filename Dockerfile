# Stage 1: install the Python packages into a virtual environment
FROM python:3.13.18-slim AS build
WORKDIR /srv
RUN python -m venv /venv
COPY requirements.txt .
RUN /venv/bin/pip install --no-cache-dir -r requirements.txt

# Stage 2: the final image - only the packages and the application code
FROM python:3.13.18-slim
ENV PATH="/venv/bin:$PATH" PYTHONUNBUFFERED=1 DB_PATH=/data/linklite.db
RUN useradd --uid 10001 --no-create-home app && mkdir /data && chown app /data
WORKDIR /srv
COPY --from=build /venv /venv
COPY app ./app
USER app
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8000/health', timeout=2)"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
