#define _GNU_SOURCE
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* Stage 1: permuted, XOR-masked calibration bytes. */
static volatile const uint8_t p[] = {0x27,0x71,0x01,0x84,0xc4,0xb9,0x1f,0xb6};
static volatile const uint8_t order[] = {4,1,7,0,6,3,2,5};
static volatile const uint8_t mask[] = {0xa7,0x19,0xd3,0x42,0x6c,0xe1,0x35,0x8b};

/* Stage 4: the archive checksum is masked by both earlier derived states. */
static volatile const uint8_t q[] = {0x89,0x35,0x15,0x32,0x95,0x04,0x36,0x39,0x87,0x58};
static volatile const uint8_t r[] = {0x55,0x7e,0x07,0x14,0x3f,0x65,0x2d,0x45,0x0e,0x53};

__attribute__((noinline)) static uint32_t roll(const unsigned char *s) {
    uint32_t x = 0x6d2b79f5u;
    for (size_t i=0; s[i]; ++i) {
        x ^= (uint32_t)s[i] + (uint32_t)(i * 0x45d9f3bu);
        x = (x << 7) | (x >> 25);
        x *= 0x27d4eb2du;
    }
    return x ^ (x >> 16) ^ 0x91c4a72bu;
}

__attribute__((noinline)) static uint64_t seal(uint32_t state) {
    uint64_t x = ((uint64_t)state << 32) | (state ^ 0xa3b1c2d3u);
    x ^= x >> 30;
    x *= 0xbf58476d1ce4e5b9ULL;
    x ^= x >> 27;
    x *= 0x94d049bb133111ebULL;
    x ^= x >> 31;
    return x ^ 0x6a09e667f3bcc909ULL;
}

__attribute__((noinline)) static void unveil(char *out,
        const volatile uint8_t *src, const volatile uint8_t *key, size_t n) {
    for (size_t i=0; i<n; ++i) out[i] = (char)(src[i] ^ key[i]);
    out[n] = '\0';
}

static int ask(const char *label, char *out, size_t cap) {
    fputs(label, stdout);
    fflush(stdout);
    if (!fgets(out, (int)cap, stdin)) return 0;
    out[strcspn(out, "\r\n")] = '\0';
    return 1;
}

static int parse_hex(const char *label, size_t digits, uint64_t *value) {
    char input[96], *end = NULL;
    if (!ask(label, input, sizeof(input)) || strlen(input) != digits) return 0;
    for (size_t i=0; i<digits; ++i) {
        const char c = input[i];
        if (!((c >= '0' && c <= '9') || (c >= 'a' && c <= 'f') ||
              (c >= 'A' && c <= 'F'))) return 0;
    }
    *value = strtoull(input, &end, 16);
    return end && *end == '\0';
}

static int open_vault(void) {
    FILE *f = fopen("flag.txt", "rb");
    if (!f) { puts("flag vault unavailable"); return 0; }
    char flag[160] = {0};
    size_t n = fread(flag, 1, sizeof(flag)-1, f);
    fclose(f);
    if (!n || !strstr(flag, "MekoDataCTF{")) {
        puts("vault format error");
        return 0;
    }
    puts("Vault opened.");
    puts(flag);
    return 1;
}

int main(void) {
    setvbuf(stdout, NULL, _IONBF, 0);
    char input[96], gate1[sizeof(p)+1], gate4[sizeof(q)+1];

    for (size_t i=0; i<sizeof(p); ++i)
        gate1[i] = (char)(p[order[i]] ^ mask[i]);
    gate1[sizeof(p)] = '\0';
    if (!ask("Layer 1/4: calibration phrase> ", input, sizeof(input)) ||
        strcmp(input, gate1)) {
        puts("calibration rejected");
        return 1;
    }

    const uint32_t state = roll((const unsigned char *)gate1);
    uint64_t supplied = 0;
    if (!parse_hex("Layer 2/4: rolling state (8 hex digits)> ", 8, &supplied) ||
        (uint32_t)supplied != state) {
        puts("state rejected");
        return 1;
    }

    const uint64_t response = seal(state);
    if (!parse_hex("Layer 3/4: seal response (16 hex digits)> ", 16, &supplied) ||
        supplied != response) {
        puts("seal rejected");
        return 1;
    }

    volatile uint8_t key[sizeof(q)];
    for (size_t i=0; i<sizeof(q); ++i) {
        const uint8_t s = (uint8_t)(state >> ((i % 4) * 8));
        const uint8_t t = (uint8_t)(response >> ((i % 8) * 8));
        key[i] = r[i] ^ s ^ t;
    }
    unveil(gate4, q, key, sizeof(q));
    if (!ask("Layer 4/4: archive checksum> ", input, sizeof(input)) ||
        strcmp(input, gate4)) {
        puts("archive rejected");
        return 1;
    }
    return open_vault() ? 0 : 1;
}
