#include <stdint.h>
#include <stdio.h>
#include <unistd.h>

struct Cargo { char manifest[32]; volatile uint32_t clearance; };
static struct Cargo cargo;

static void win(void) {
    FILE *f = fopen("/flag.txt", "r"); char out[256] = {0};
    if (!f) { puts("flag file unavailable"); return; }
    fgets(out, sizeof(out), f); fclose(f); puts(out);
}

int main(void) {
    uint16_t declared = 0;
    setvbuf(stdout, NULL, _IONBF, 0);
    cargo.clearance = 0;
    puts("Cargo manifest byte count:");
    if (scanf("%hu", &declared) != 1) return 0;
    uint8_t checked = (uint8_t)declared;
    if (checked > sizeof(cargo.manifest)) { puts("manifest too large"); return 0; }
    puts("Manifest bytes:");
    (void)getchar();
    (void)read(STDIN_FILENO, cargo.manifest, declared); /* Uses the untruncated length. */
    if (cargo.clearance == 0x4d454b4f) win(); else puts("Cargo accepted.");
    return 0;
}
