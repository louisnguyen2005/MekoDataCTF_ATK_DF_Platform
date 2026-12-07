FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends gcc libc6-dev socat && rm -rf /var/lib/apt/lists/* && useradd --system --uid 10001 ctf
WORKDIR /srv/challenge
COPY challenge.c .
RUN gcc -O0 -fno-stack-protector -fno-pie -no-pie -U_FORTIFY_SOURCE -Wno-format-security -o challenge challenge.c && chown -R ctf:ctf /srv/challenge
USER ctf
EXPOSE 31337
CMD ["socat", "TCP-LISTEN:31337,reuseaddr,fork", "EXEC:/srv/challenge/challenge,stderr"]
