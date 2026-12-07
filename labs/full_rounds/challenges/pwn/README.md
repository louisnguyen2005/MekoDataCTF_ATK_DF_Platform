# Pwn challenge containers

The two supplied ELF files are preserved in their own directories and exposed as interactive TCP services by `../compose.yml`. Each challenge runs on its own internal network. One fixed-destination gateway publishes all player ports without giving challenge processes outbound network access:

| Challenge | Port | Training target |
| --- | ---: | --- |
| Veighty Machinery | 31337 | Bytecode cannon and native execution boundary |
| Treasury | 31338 | Admin-only logs and memory-safety flaw in the menu workflow |

Each challenge container runs as an unprivileged UID with a read-only root filesystem, no Linux capabilities, no new privileges, a private internal network, and CPU, memory, process, and connection-time limits. The per-tick flag is mounted read-only at `/run/flag`; successful code execution in the challenge can read it.

## Run locally

Create one flag file for each challenge and keep the same file paths between ticks. Update each file in place so Docker's bind mount sees the new tick value.

```sh
install -d -m 0700 /var/lib/mekodatactf/flags/team1/rev
printf '%s\n' 'MekoDataCTF{replace_with_tick_flag}' > /var/lib/mekodatactf/flags/team1/veighty.flag
printf '%s\n' 'MekoDataCTF{replace_with_tick_flag}' > /var/lib/mekodatactf/flags/team1/treasury.flag
printf '%s\n' 'MekoDataCTF{replace_with_tick_flag}' > /var/lib/mekodatactf/flags/team1/rev/flag.txt
chown 10001:10001 /var/lib/mekodatactf/flags/team1/*.flag /var/lib/mekodatactf/flags/team1/rev/flag.txt
chmod 0400 /var/lib/mekodatactf/flags/team1/*.flag /var/lib/mekodatactf/flags/team1/rev/flag.txt
VEIGHTY_FLAG_FILE=/var/lib/mekodatactf/flags/team1/veighty.flag \
TREASURY_FLAG_FILE=/var/lib/mekodatactf/flags/team1/treasury.flag \
REV_CHALLENGE_DIR=/var/lib/mekodatactf/flags/team1/rev \
docker compose -f ../compose.yml up --build -d
```

The Rev directory must contain `flag.txt`. The ForcAD profile registers all three services. `provisioning/install-meko-challenges.yml` deploys this Compose stack, creates host-protected tick files, and starts the authenticated flag agent. The checker puts and retrieves flags through that agent; Rev GET additionally replays the four-layer solver against the live service.
