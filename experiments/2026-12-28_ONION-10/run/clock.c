/* ONION-10: у проверяемых программ настенные часы стоят на 28.12.2026, 12:00:00 UTC. Отсчёт промежутков (монотонные часы) и ожидание — настоящие.
   Подключается через LD_PRELOAD. Готовая libfaketime не подошла: при ней ломалось ожидание (clock_nanosleep отвечал EINVAL). */
#define _GNU_SOURCE
#include <sys/syscall.h>
#include <sys/time.h>
#include <time.h>
#include <unistd.h>
#define NOW 1798459200
int clock_gettime(clockid_t c, struct timespec *t) {
    if (c == CLOCK_REALTIME || c == CLOCK_REALTIME_COARSE) { t->tv_sec = NOW; t->tv_nsec = 0; return 0; }
    return (int)syscall(SYS_clock_gettime, c, t);
}
int gettimeofday(struct timeval *restrict t, void *restrict z) { (void)z; t->tv_sec = NOW; t->tv_usec = 0; return 0; }
time_t time(time_t *t) { if (t) *t = NOW; return NOW; }
