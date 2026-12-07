#include <stdio.h>
#include <stdlib.h>

static volatile int authorized = 0;

static void win(void) {
    FILE *f = fopen("/flag.txt", "r"); char out[256] = {0};
    if (!f) { puts("flag file unavailable"); return; }
    fgets(out, sizeof(out), f); fclose(f); puts(out);
}

int main(void) {
    char input[256];
    setvbuf(stdout, NULL, _IONBF, 0);
    puts("Maintenance format console. Input:");
    if (!fgets(input, sizeof(input), stdin)) return 0;
    printf(input, (void *)&authorized); /* Deliberate format-string flaw. */
    if (authorized != 0) win(); else puts("Gate remains locked.");
    return 0;
}
