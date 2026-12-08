#include <stdio.h>
#include <stdlib.h>
#include <string.h>

struct Note { char header[32]; char text[256]; };
static struct Note *current;
static int was_freed;

static void show_note(void) {
    if (!was_freed) { puts("Archived note is sealed."); return; }
    puts(current ? current->text : "No note.");
}

int main(void) {
    setvbuf(stdout, NULL, _IONBF, 0);
    current = calloc(1, sizeof(*current));
    if (!current) return 1;
    strcpy(current->header, "archived incident");
    FILE *f = fopen("/flag.txt", "r");
    if (f) { (void)fgets(current->text, sizeof(current->text), f); fclose(f); }
    char command[16];
    puts("Archivist commands: d=delete, s=show, q=quit");
    while (fgets(command, sizeof(command), stdin)) {
        if (command[0] == 'd') { if (!was_freed) { free(current); was_freed = 1; } puts("Note deleted."); }
        else if (command[0] == 's') show_note();
        else if (command[0] == 'q') break;
        else puts("Unknown command.");
    }
    puts("Session closed.");
    return 0;
}
