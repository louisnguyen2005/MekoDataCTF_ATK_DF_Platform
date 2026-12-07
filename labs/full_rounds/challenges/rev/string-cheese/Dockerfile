FROM python:3.12-slim-trixie
WORKDIR /challenge-data
COPY serve.py /usr/local/bin/serve.py
COPY rev/string-cheese/challenge /challenge/challenge
RUN chmod 0555 /challenge/challenge /usr/local/bin/serve.py
USER 10001:10001
EXPOSE 31339
ENTRYPOINT ["python", "/usr/local/bin/serve.py", "--binary", "/challenge/challenge", "--cwd", "/challenge-data", "--port", "31339", "--timeout", "120"]
