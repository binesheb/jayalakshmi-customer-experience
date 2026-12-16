# Small Python runtime image. Keep dependency versions pinned in requirements.txt.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --system --uid 10001 --create-home appuser
# Copy only runtime source and static assets; .dockerignore excludes local secrets/data.
COPY app ./app
COPY frontend ./frontend
RUN mkdir -p /data/branding && chown -R appuser:appuser /app /data
# Run the API as an unprivileged user; writable branding is mounted at /data.
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=20s --timeout=5s --start-period=20s --retries=5 CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health',timeout=4)"
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8000"]
