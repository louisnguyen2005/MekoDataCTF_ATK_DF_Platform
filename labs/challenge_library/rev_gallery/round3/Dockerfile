FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends gcc libc6-dev socat && rm -rf /var/lib/apt/lists/* && useradd --system --uid 10001 ctf
WORKDIR /srv/challenge
COPY challenge.c .
ARG VARIANT=1
RUN gcc -O2 -s -fno-ident -DVARIANT=${VARIANT} -o challenge challenge.c && chown -R ctf:ctf /srv/challenge
USER ctf
EXPOSE 31339
CMD ["socat", "TCP-LISTEN:31339,reuseaddr,fork", "EXEC:/srv/challenge/challenge,stderr"]
