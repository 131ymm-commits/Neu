/* FMM-01, самопроверка ядра fmm/flipcore.h изнутри (проверяющий, раунд 1; предлагается как fmm/test_flipcore.c).
   Сверка — своими функциями, а не функциями ядра: ранг над Z2 и несводимость (KM Def. 2, 2212.01175) — перебором групп;
   уравнения Брента над Z2 — накоплением Z[x][y]. Ядро — предмет проверки.
   Режимы:
     rng s N       — N чисел rnd() после seed_rng(s) и N значений rndn(3), rndn(7), rndn(27) (эталон — test_fmm_c.py);
     walk n m p seed steps every plus_every — блуждание flip_once (и plus_once каждые plus_every шагов, 0 — нет);
                     каждые every шагов и после каждого плюс-перехода: несводимость и уравнения Брента; итог «OK R flips plus»;
     cover n m p trials — из школьной схемы: trials раз «вернуть схему, один flip_once»; число разных исходов.
   Сборка: gcc -O2 -I fmm -o test_flipcore test_flipcore.c */
#include "flipcore.h"

static int rank2(const u64 *v, int c) {
    u64 b[64]; int r = 0; memset(b, 0, sizeof b);
    for (int i = 0; i < c; i++) {
        u64 x = v[i];
        for (int k = 63; k >= 0 && x; k--)
            if ((x >> k) & 1) { if (b[k]) x ^= b[k]; else { b[k] = x; r++; x = 0; } }
    }
    return r;
}

static int irreducible_bf(void) {
    static u64 v[MAXR];
    for (int k = 0; k < R; k++) if (!T[k][0] || !T[k][1] || !T[k][2]) return 0;
    for (int x = 0; x < 3; x++)
        for (int k = 0; k < R; k++) {
            int first = 1;
            for (int q = 0; q < k; q++) if (T[q][x] == T[k][x]) { first = 0; break; }
            if (!first) continue;
            for (int y = 0; y < 3; y++) {
                if (y == x) continue;
                int c = 0;
                for (int q = 0; q < R; q++) if (T[q][x] == T[k][x]) v[c++] = T[q][y];
                if (rank2(v, c) < c) return 0;
            }
        }
    return 1;
}

static int brent_bf(int n, int m, int p) {
    static u64 Z[64][64];
    memset(Z, 0, sizeof Z);
    for (int r = 0; r < R; r++)
        for (int x = 0; x < n * m; x++) if ((T[r][0] >> x) & 1)
            for (int y = 0; y < m * p; y++) if ((T[r][1] >> y) & 1) Z[x][y] ^= T[r][2];
    for (int i = 0; i < n; i++) for (int j = 0; j < m; j++) for (int j2 = 0; j2 < m; j2++) for (int k = 0; k < p; k++) {
        u64 want = (j == j2) ? (1ULL << (i * p + k)) : 0;
        if (Z[i * m + j][j2 * p + k] != want) return 0;
    }
    for (int r = 0; r < R; r++) {  /* нет битов вне формата */
        if ((n * m < 64 && (T[r][0] >> (n * m))) || (m * p < 64 && (T[r][1] >> (m * p))) || (n * p < 64 && (T[r][2] >> (n * p)))) return 0;
    }
    return 1;
}

int main(int argc, char **argv) {
    if (argc < 2) return 2;
    if (!strcmp(argv[1], "rng") && argc == 4) {
        u64 s = strtoull(argv[2], 0, 10); int N = atoi(argv[3]);
        seed_rng(s);
        for (int i = 0; i < N; i++) printf("%lx\n", rnd());
        seed_rng(s);
        for (int i = 0; i < N; i++) {  /* по одному вызову на оператор: порядок аргументов printf в C не задан */
            int a = rndn(3); int b = rndn(7); int c = rndn(27); printf("%d %d %d\n", a, b, c);
        }
        return 0;
    }
    if (!strcmp(argv[1], "walk") && argc == 9) {
        int n = atoi(argv[2]), m = atoi(argv[3]), p = atoi(argv[4]);
        u64 s = strtoull(argv[5], 0, 10); long long steps = atoll(argv[6]), every = atoll(argv[7]), pe = atoll(argv[8]);
        seed_rng(s); standard(n, m, p); full_reduce();
        if (!irreducible_bf() || !brent_bf(n, m, p)) { printf("FAIL start\n"); return 1; }
        long long flips = 0, plus = 0;
        for (long long t = 1; t <= steps; t++) {
            if (flip_once()) flips++;
            if (pe && t % pe == 0) {
                if (plus_once()) plus++;
                if (!irreducible_bf() || !brent_bf(n, m, p)) { printf("FAIL plus %lld\n", t); return 1; }
            }
            if (t % every == 0 && (!irreducible_bf() || !brent_bf(n, m, p))) { printf("FAIL step %lld R %d\n", t, R); return 1; }
        }
        printf("OK %d %lld %lld\n", R, flips, plus);
        return 0;
    }
    if (!strcmp(argv[1], "cover") && argc == 6) {
        int n = atoi(argv[2]), m = atoi(argv[3]), p = atoi(argv[4]); long long trials = atoll(argv[5]);
        static u64 S0[MAXR][3]; static u64 seen[1 << 16]; int R0, distinct = 0;
        seed_rng(12345); standard(n, m, p); full_reduce(); R0 = R; memcpy(S0, T, sizeof(u64) * 3 * R0);
        for (long long t = 0; t < trials; t++) {
            memcpy(T, S0, sizeof(u64) * 3 * R0); R = R0;
            if (!flip_once()) continue;
            if (R != R0) { printf("FAIL rank %d\n", R); return 1; }
            u64 h = 1469598103934665603ULL;
            for (int k = 0; k < R; k++) for (int q = 0; q < 3; q++) if (T[k][q] != S0[k][q]) { h = (h ^ (u64)(k * 3 + q)) * 1099511628211ULL; h = (h ^ T[k][q]) * 1099511628211ULL; }
            u64 slot = h & 0xFFFF;
            while (seen[slot] && seen[slot] != (h | 1)) slot = (slot + 1) & 0xFFFF;
            if (!seen[slot]) { seen[slot] = h | 1; distinct++; }
        }
        printf("%d\n", distinct);
        return 0;
    }
    return 2;
}
