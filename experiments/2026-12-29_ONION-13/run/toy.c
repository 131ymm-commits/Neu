/* ONION-13, игрушечные программы с заранее известным ответом. Одна запись — отдельная программа (-DONLY=n), все вместе — «химера»: кого играть, решает имя файла.
   Отвечают на любую просьбу с номером пустым списком инструментов — этого хватает для initialize и tools/list. */
#include <libgen.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#define DATA(sym, file) __asm__(".section .rodata\n.balign 4096\n.globl " #sym "\n" #sym ":\n.incbin \"" file "\"\n.balign 4096\n.globl " #sym "_end\n" #sym "_end:\n.previous\n"); extern const unsigned char sym[], sym##_end[];
#if !defined(ONLY) || ONLY == 1
DATA(own1, "own1")
#endif
#if !defined(ONLY) || ONLY == 2
DATA(own2, "own2")
#endif
#if !defined(ONLY) || ONLY == 3
DATA(own3, "own3")
#endif
#if !defined(ONLY) || ONLY == 4
DATA(own4, "own4")
#endif
#if !defined(ONLY) || ONLY == 5
DATA(own5, "own5")
#endif
#if !defined(ONLY) || ONLY == 6
DATA(own6, "own6")
#endif
#if !defined(ONLY) || ONLY == 5 || ONLY == 6
DATA(twin, "twin")
#endif
static volatile unsigned long sum;
static void walk(const unsigned char *a, const unsigned char *b) { size_t n = (b - a) / 4096; for (size_t i = 0; i < n; i++) sum += a[(i * 7919) % n * 4096]; }          /* вразброс, как настоящая программа */
int main(int argc, char **argv) {
    int who = 0; (void)argc; const char *names[] = {"", "quiet", "walker", "sleeper", "eater", "twin1", "twin2", "mute"}; char *me = basename(argv[0]);
    for (int i = 1; i < 8; i++) if (!strcmp(me, names[i])) who = i;
    if (!who || who == 7) return 9;                                                     /* mute молчит: заканчивается, не ответив */
    (void)walk;
#if !defined(ONLY) || ONLY == 2
    if (who == 2) walk(own2, own2_end);
#endif
#if !defined(ONLY) || ONLY == 1
    sum += own1[0];
#endif
#if !defined(ONLY) || ONLY == 3
    sum += own3[0];
#endif
#if !defined(ONLY) || ONLY == 4
    sum += own4[0];
#endif
#if !defined(ONLY) || ONLY == 5
    sum += own5[0] + twin[0];
#endif
#if !defined(ONLY) || ONLY == 6
    sum += own6[0] + twin[0];
#endif
    if (who == 3) usleep(200000);
    if (who == 4) { char *p = malloc(100u << 20); memset(p, 1, 100u << 20); sum += p[12345]; }
    char *line = NULL; size_t cap = 0;
    while (getline(&line, &cap, stdin) > 0) { char *id = strstr(line, "\"id\":"); if (id) { printf("{\"jsonrpc\":\"2.0\",\"id\":%ld,\"result\":{\"tools\":[]}}\n", strtol(id + 5, NULL, 10)); fflush(stdout); } }
    return 0;
}
