#include <stdint.h>
#include <stdio.h>

struct ControlRoom { volatile int authorized; int switches[4]; };
static struct ControlRoom room;

static void win(void) {
    FILE *f = fopen("/flag.txt", "r"); char out[256] = {0};
    if (!f) { puts("flag file unavailable"); return; }
    fgets(out, sizeof(out), f); fclose(f); puts(out);
}

int main(void) {
    int index, value;
    setvbuf(stdout, NULL, _IONBF, 0);
    room.authorized = 0;
    puts("Switch index and value:");
    if (scanf("%d %d", &index, &value) != 2) return 0;
    room.switches[index] = value; /* No lower or upper bound check. */
    if (room.authorized == 0x4d454b4f) win(); else puts("Switch updated.");
    return 0;
}
