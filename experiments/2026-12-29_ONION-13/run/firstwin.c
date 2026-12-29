/* ONION-13: сколько проходит от запуска программы до появления её окна.
   firstwin СЕКУНД ПРОГРАММА [слова…] — печатает «открыла СЕКУНД ШИРИНА ВЫСОТА» или «нет: причина» и ждёт, пока его не остановят.
   Окном считается первое показанное окно верхнего уровня не меньше 200×100: служебные окошки мельче. Сборка: gcc -O2 firstwin.c -lX11 -o firstwin */
#include <X11/Xlib.h>
#include <fcntl.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + t.tv_nsec / 1e9; }
static int quiet(Display *d, XErrorEvent *e) { (void)d; (void)e; return 0; }          /* окно могло исчезнуть, пока спрашивали о нём */
static void say(const char *s) { puts(s); fflush(stdout); pause(); }
int main(int n, char **v) {
    if (n < 3) return 2;
    double limit = atof(v[1]); Display *d = XOpenDisplay(NULL);
    if (!d) say("нет: экран не открылся");
    XSetErrorHandler(quiet); XSelectInput(d, DefaultRootWindow(d), SubstructureNotifyMask); XSync(d, False);
    double t0 = now(); pid_t p = fork();
    if (!p) { close(ConnectionNumber(d)); int z = open("/dev/null", O_RDWR); dup2(z, 0); dup2(z, 1); dup2(z, 2); execv(v[2], v + 2); _exit(127); }
    double end = t0 + limit; int gone = 0;
    for (;;) {
        while (XPending(d)) {
            XEvent e; XNextEvent(d, &e); XWindowAttributes a;
            if (e.type == MapNotify && XGetWindowAttributes(d, e.xmap.window, &a) && a.width >= 200 && a.height >= 100) { printf("открыла %.6f %d %d\n", now() - t0, a.width, a.height); fflush(stdout); pause(); }
        }
        if (!gone && waitpid(p, NULL, WNOHANG) == p) { gone = 1; if (now() + 2 < end) end = now() + 2; }          /* дело могло перейти к потомку: ждём окно ещё две секунды */
        if (now() > end) say(gone ? "нет: программа закончилась без окна" : "нет: окна не дождались");
        struct pollfd f = {ConnectionNumber(d), POLLIN, 0}; poll(&f, 1, 20);
    }
}
