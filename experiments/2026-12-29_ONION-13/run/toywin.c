/* ONION-13, игрушечная программа с окном: читает свой кусок вразброс, ждёт NAP микросекунд и открывает окно. */
#include <X11/Xlib.h>
#include <unistd.h>
__asm__(".section .rodata\n.balign 4096\n.globl own\nown:\n.incbin \"" OWN "\"\n.balign 4096\n.globl own_end\nown_end:\n.previous\n"); extern const unsigned char own[], own_end[];
int main(void) {
    volatile unsigned long s = 0; size_t n = (own_end - own) / 4096; for (size_t i = 0; i < n; i++) s += own[(i * 7919) % n * 4096];
    usleep(NAP); Display *d = XOpenDisplay(NULL); if (!d) return 1;
    XMapWindow(d, XCreateSimpleWindow(d, DefaultRootWindow(d), 0, 0, 1, 1, 0, 0, 0)); XMapWindow(d, XCreateSimpleWindow(d, DefaultRootWindow(d), 0, 0, 640, 480, 0, 0, 0)); XFlush(d); for (;;) pause();
}
