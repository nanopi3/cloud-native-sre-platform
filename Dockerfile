FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -u 10001 -m app && mkdir /archive && chown app:app /archive
COPY sre_platform ./sre_platform
USER 10001
CMD ["python", "-m", "sre_platform.api"]
