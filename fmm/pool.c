/* FMM-01: алгоритм 2 Kauers–Moosbauer (arXiv 2212.01175, Alg. 2, стр. 9 текста pdf) — пул схем на каждом уровне ранга.
   Уровень r: пока в новом пуле меньше s схем — взять случайную схему пула r и применить к ней алгоритм 1 KM
   (fmm/flipcore.h, km_alg1: до ℓ шагов KM с просмотром соседей, до первого сведения); схема ранга r − 1 (ровно одно сведение,
   как reduce() в коде KM 2022; если она ещё сводима, её сведёт шаг 3 алгоритма 1 на следующем уровне) идёт в новый пул.
   Полный новый пул — уровень r − 1. Конец — цель, предел времени (тогда пул неполного уровня, если в нём есть схемы, —
   последний уровень) или пустой новый пул. У KM в статье: ℓ = 10⁶, s = 20000, старт — школьная схема; предела времени
   в Alg. 2 нет (seconds 0 — у нас тоже нет: недостижимый уровень тогда не кончится).
   Переходы, сведение и инвариант — fmm/flipcore.h (шапка fmm/flip.c).
   Запуск: pool n m p seed ell s target seconds [init]
   Вывод — как у fmm/flip.c (разбор — fmm/verify.py): «B ранг flip секунды» на каждый новый уровень и «P ранг размер_пула
   вызовов_алгоритма_1»; в конце «S лучший flips секунд вызовов 0 0 reductions 0», первая схема пула лучшего ранга, затем
   «C ранг» и последняя схема пула. */
#include "flipcore.h"

static u64 *P, *Q; static int *PR, *QR;

static void put(u64 *pool, int *ranks, int k, int maxr) { memcpy(pool + (size_t)k * maxr * 3, T, sizeof(u64) * 3 * R); ranks[k] = R; }
static void get(u64 *pool, int *ranks, int k, int maxr) { R = ranks[k]; memcpy(T, pool + (size_t)k * maxr * 3, sizeof(u64) * 3 * R); }

int main(int argc, char **argv) {
    if (argc < 9) { fprintf(stderr, "pool n m p seed ell s target seconds [init]\n"); return 2; }
    int n = atoi(argv[1]), m = atoi(argv[2]), p = atoi(argv[3]);
    u64 seed = strtoull(argv[4], 0, 10); long long ell = atoll(argv[5]); int s = atoi(argv[6]), target = atoi(argv[7]); double secs = atof(argv[8]);
    if (n < 1 || m < 1 || p < 1 || n * m > 64 || m * p > 64 || n * p > 64 || s < 1) { fprintf(stderr, "формат вне 64 бит или s < 1\n"); return 2; }
    seed_rng(seed);
    if (argc > 9) { if (!load(argv[9])) { fprintf(stderr, "init?\n"); return 2; } } else standard(n, m, p);
    int maxr = R;  /* ранг в пуле только падает */
    P = malloc(sizeof(u64) * 3 * (size_t)maxr * s); Q = malloc(sizeof(u64) * 3 * (size_t)maxr * s);
    PR = malloc(sizeof(int) * s); QR = malloc(sizeof(int) * s);
    if (!P || !Q || !PR || !QR) { fprintf(stderr, "нет памяти\n"); return 2; }
    int np = 1, level = R; put(P, PR, 0, maxr);
    double t0 = now(), deadline = secs > 0 ? t0 + secs : 0; long long flips = 0, tries_all = 0; int out_of_time = 0;
    printf("B %d 0 0\nP %d 1 0\n", level, level); fflush(stdout);
    while ((!target || level > target) && !out_of_time) {
        int nq = 0; long long tries = 0;
        while (nq < s) {
            if (deadline > 0 && now() > deadline) { out_of_time = 1; break; }
            get(P, PR, rndn(np), maxr); tries++;
            long long r = km_alg1(ell, &flips, deadline);
            if (r == -2) { out_of_time = 1; break; }
            if (r >= 0) {
                if (R != level - 1) { fprintf(stderr, "алгоритм 1: ранг %d вместо %d\n", R, level - 1); return 3; }
                put(Q, QR, nq++, maxr);
            }
        }
        tries_all += tries;
        if (nq == 0) break;
        u64 *x = P; P = Q; Q = x; int *y = PR; PR = QR; QR = y; np = nq; level--;
        printf("B %d %lld %.3f\nP %d %d %lld\n", level, flips, now() - t0, level, np, tries); fflush(stdout);
    }
    printf("S %d %lld %.3f %lld 0 0 %lld 0\n", level, flips, now() - t0, tries_all, nred);
    get(P, PR, 0, maxr); dump(T, R);
    get(P, PR, np - 1, maxr); printf("C %d\n", R); dump(T, R);
    return 0;
}
