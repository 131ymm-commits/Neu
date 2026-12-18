/* FMM-01 р2 проверяющего: косвенная оценка частоты каскадов сведений (событие сведения, после которого схема ещё сводима).
   У кода KM 2023 сведение — по одной паре за событие (tensor.cpp: reduce() из flip() и return); остаток каскада там
   не сводится до следующего вызова, и flip по такой паре даёт нулевой множитель. Здесь — наше ядро, блуждание walk 0
   с плюс-переходами (как П3б у нас): сколько событий сведения дали два и больше сведения подряд.
   Сборка: gcc -O2 -I <fmm> -o cascade cascade.c; запуск: cascade n m p seed iters L */
#include "flipcore.h"
int main(int argc, char **argv) {
    int n = atoi(argv[1]), m = atoi(argv[2]), p = atoi(argv[3]); u64 s = strtoull(argv[4], 0, 10);
    long long iters = atoll(argv[5]), L = atoll(argv[6]);
    seed_rng(s); standard(n, m, p); full_reduce(); walk_init();
    long long ev = 0, ev2 = 0, l = 0, plus = 0, evp = 0, evp2 = 0; int best = R;
    for (long long t = 0; t < iters; t++) {
        long long r0 = nred; int f = iterate(0);
        if (f == 2) { ev++; if (nred - r0 >= 2) ev2++; l = 0; } else l++;
        if (R < best) best = R;
        if (L > 0 && l > L) { long long r1 = nred; int R1 = R; plus_once(); plus++; l = 0; if (nred > r1) { evp++; if (R < R1) evp2++; } }
    }
    printf("событий сведения после flip %lld, из них каскад (>= 2 сведения) %lld; плюс-переходов %lld, после плюса сведений было %lld, ранг упал ниже прежнего %lld; лучший ранг %d\n",
           ev, ev2, plus, evp, evp2, best);
    return 0;
}
