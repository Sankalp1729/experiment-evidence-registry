FROM python:3.11.9-slim-bookworm
WORKDIR /app
COPY requirements-lock.txt .
RUN python -m pip install --no-cache-dir --require-hashes -r requirements-lock.txt \
    && mkdir runtime && chown 10001:10001 runtime
COPY registry registry
COPY reports reports
USER 10001:10001
RUN for report in reports/observed/*.json; do python -m registry.cli register "$report" >/dev/null || exit 1; done
EXPOSE 8102
CMD ["python", "-m", "uvicorn", "registry.api:app", "--host", "0.0.0.0", "--port", "8102"]
