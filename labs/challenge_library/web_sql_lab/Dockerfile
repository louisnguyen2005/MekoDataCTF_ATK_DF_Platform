FROM python:3.12-alpine
WORKDIR /app
COPY server.py /app/server.py
RUN addgroup -S ctf && adduser -S -G ctf ctf && mkdir /data && chown ctf:ctf /data
USER ctf
EXPOSE 8080
CMD ["python3", "-u", "/app/server.py"]
