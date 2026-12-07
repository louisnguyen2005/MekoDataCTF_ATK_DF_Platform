FROM python:3.12-slim-trixie
WORKDIR /challenge
COPY serve.py /usr/local/bin/serve.py
COPY pwn/veighty-machinery/challenge /challenge/challenge
RUN chmod 0555 /challenge/challenge /usr/local/bin/serve.py
USER 10001:10001
EXPOSE 31337
ENTRYPOINT ["python", "/usr/local/bin/serve.py", "--binary", "/challenge/challenge", "--cwd", "/challenge", "--port", "31337"]
