FROM python:3.12-slim-bookworm
COPY gateway.py /usr/local/bin/gateway.py
RUN chmod 0555 /usr/local/bin/gateway.py
USER 10001:10001
ENTRYPOINT ["python", "/usr/local/bin/gateway.py"]
