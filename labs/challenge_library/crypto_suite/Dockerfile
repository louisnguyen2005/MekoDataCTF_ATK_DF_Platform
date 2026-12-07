FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8091 CHALLENGE_ID=crypto.rsa.broadcast CHALLENGE_DB=/data/crypto-suite.sqlite
WORKDIR /srv/challenge
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --system --uid 10001 --home-dir /nonexistent app
COPY service.py checker.py ./
RUN mkdir -p /data && chown app:app /data
USER app
EXPOSE 8091
CMD ["python", "service.py"]
