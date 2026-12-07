#define _GNU_SOURCE
#include <stdio.h>
#include <unistd.h>

__attribute__((noinline)) void win(void) {
    FILE *f = fopen("/flag.txt", "r");
    char out[256] = {0};
    if (!f) { puts("flag file unavailable"); return; }
    fgets(out, sizeof(out), f); fclose(f); puts(out);
}

int main(void) {
    char name[32];
    setvbuf(stdout, NULL, _IONBF, 0);
    puts("Buoy console. Send the vessel name:");
    (void)read(STDIN_FILENO, name, 128);
    puts("Signal logged.");
    return 0;
}
