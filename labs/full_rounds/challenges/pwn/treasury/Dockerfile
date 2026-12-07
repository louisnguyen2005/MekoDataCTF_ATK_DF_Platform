FROM python:3.12-slim-trixie
WORKDIR /challenge
COPY serve.py /usr/local/bin/serve.py
COPY pwn/treasury/challenge /challenge/challenge
RUN mkdir -p /challenge/data && chmod 0555 /challenge/challenge /usr/local/bin/serve.py \
    && chown 10001:10001 /challenge/data
USER 10001:10001
EXPOSE 31338
ENTRYPOINT ["python", "/usr/local/bin/serve.py", "--binary", "/challenge/challenge", "--cwd", "/challenge", "--port", "31338"]
