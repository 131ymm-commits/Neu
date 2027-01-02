/* FMM-01, самопроверка ядра fmm/flipcore.h изнутри. Написал проверяющий (раунд 1, reviewer/rounds/2026-12-15_FMM-01_1/test_flipcore.c,
   коммит 77cfc6b3, sha256 98cb1517457ddb74…); перенёс в fmm/ и приспособил к новому ядру автор кода (Claude) после раунда 1:
   - walk и cover вызывают iterate(kind) (flip и сведение, как в fmm/flip.c) вместо прежнего flip_once; после школьной схемы
     и после каждого возврата схемы — walk_init() (списки пар и хеш); kind — необязательный последний аргумент (0 — равномерный
     flip, 1 — шаг KM с просмотром соседей);
   - новый режим look — шаг 4 алгоритма 1 KM: на состояниях равномерного блуждания перебором своими функциями найти все
     упорядоченные flip, после которых схема сводима; step_km обязан сделать один из них (возврат 2), а если таких нет —
     flip в несводимую схему (возврат 1) и не повторить сразу свой прошлый flip (шаг назад).
   Сверка — своими функциями, а не функциями ядра: ранг над Z2 и несводимость (KM Def. 2, 2212.01175) — перебором групп;
   уравнения Брента над Z2 — накоплением Z[x][y]. Ядро — предмет проверки.
   Режимы:
     rng s N       — N чисел rnd() после seed_rng(s) и N значений rndn(3), rndn(7), rndn(27) (эталон — test_fmm_c.py);
     walk n m p seed steps every plus_every [kind] — блуждание iterate(kind) (и plus_once каждые plus_every шагов, 0 — нет);
                     каждые every шагов и после каждого плюс-перехода: несводимость и уравнения Брента; итог «OK R flips plus»;
     cover n m p trials [kind] — из школьной схемы: trials раз «вернуть схему, один iterate(kind)»; число разных исходов;
     look n m p seed steps every — каждое every-е состояние равномерного блуждания и каждое состояние перед сведением:
                     проверка step_km перебором (итог «OK состояний состояний_со_сводимым_соседом проверок_шага_назад
                     сводимых_соседей_частного_вида сводимых_соседей_только_общего_вида»; частный вид — пара с двумя общими
                     множителями или нулевой множитель, общий — сведение группы из трёх и больше, KM Def. 2 при |J| ≥ 2).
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
    if (!strcmp(argv[1], "walk") && (argc == 9 || argc == 10)) {
        int n = atoi(argv[2]), m = atoi(argv[3]), p = atoi(argv[4]), kind = argc == 10 ? atoi(argv[9]) : 0;
        u64 s = strtoull(argv[5], 0, 10); long long steps = atoll(argv[6]), every = atoll(argv[7]), pe = atoll(argv[8]);
        seed_rng(s); standard(n, m, p); full_reduce(); walk_init();
        if (!irreducible_bf() || !brent_bf(n, m, p)) { printf("FAIL start\n"); return 1; }
        long long flips = 0, plus = 0;
        for (long long t = 1; t <= steps; t++) {
            if (iterate(kind)) flips++;
            if (pe && t % pe == 0) {
                if (plus_once()) plus++;
                if (!irreducible_bf() || !brent_bf(n, m, p)) { printf("FAIL plus %lld\n", t); return 1; }
            }
            if (t % every == 0 && (!irreducible_bf() || !brent_bf(n, m, p))) { printf("FAIL step %lld R %d\n", t, R); return 1; }
        }
        printf("OK %d %lld %lld\n", R, flips, plus);
        return 0;
    }
    if (!strcmp(argv[1], "cover") && (argc == 6 || argc == 7)) {
        int n = atoi(argv[2]), m = atoi(argv[3]), p = atoi(argv[4]), kind = argc == 7 ? atoi(argv[6]) : 0; long long trials = atoll(argv[5]);
        static u64 S0[MAXR][3]; static u64 seen[1 << 16]; int R0, distinct = 0;
        seed_rng(12345); standard(n, m, p); full_reduce(); R0 = R; memcpy(S0, T, sizeof(u64) * 3 * R0);
        for (long long t = 0; t < trials; t++) {
            memcpy(T, S0, sizeof(u64) * 3 * R0); R = R0; walk_init();
            if (!iterate(kind)) continue;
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
    if (!strcmp(argv[1], "look") && argc == 8) {
        int n = atoi(argv[2]), m = atoi(argv[3]), p = atoi(argv[4]);
        u64 s = strtoull(argv[5], 0, 10); long long steps = atoll(argv[6]), every = atoll(argv[7]);
        static u64 S0[MAXR][3], S2[MAXR][3]; int R0, R2, states = 0, red_nb = 0, nobt = 0; long n_pair = 0, n_gen = 0;
        seed_rng(s); standard(n, m, p); full_reduce(); walk_init();
        for (long long t = 1; t <= steps; t++) {
            R0 = R; memcpy(S0, T, sizeof(u64) * 3 * R0);
            int fi = iterate(0);
            if (fi != 2 && t % every) continue;   /* проверяются: каждое every-е состояние и каждое состояние перед сведением */
            R2 = R; memcpy(S2, T, sizeof(u64) * 3 * R2);
            memcpy(T, S0, sizeof(u64) * 3 * R0); R = R0;
            int cnt = 0;  /* перебор своими функциями: все упорядоченные flip (a, b) по общему множителю в позиции q */
            for (int q = 0; q < 3; q++) {
                int o1 = q == 0 ? 1 : 0, o2 = q == 2 ? 1 : 2;
                for (int a = 0; a < R; a++) for (int b = 0; b < R; b++) {
                    if (a == b || T[a][q] != T[b][q]) continue;
                    T[a][o1] ^= T[b][o1]; T[b][o2] ^= T[a][o2];
                    if (!brent_bf(n, m, p)) { printf("FAIL flip breaks Brent\n"); return 1; }
                    if (!irreducible_bf()) {
                        cnt++;
                        int pairlike = 0;  /* сведение частного вида: два общих множителя у пары или нулевой множитель */
                        for (int u = 0; u < R && !pairlike; u++) {
                            if (!T[u][0] || !T[u][1] || !T[u][2]) pairlike = 1;
                            for (int v = u + 1; v < R && !pairlike; v++)
                                if ((T[u][0] == T[v][0]) + (T[u][1] == T[v][1]) + (T[u][2] == T[v][2]) >= 2) pairlike = 1;
                        }
                        if (pairlike) n_pair++; else n_gen++;
                    }
                    T[b][o2] ^= T[a][o2]; T[a][o1] ^= T[b][o1];
                }
            }
            if (fi == 2 && !cnt) { printf("FAIL t %lld: iterate свёл, а сводимых соседей перебор не нашёл\n", t); return 1; }
            states++; if (cnt) red_nb++;
            walk_init(); int a_, b_, f = step_km(&a_, &b_);
            if (!f || !brent_bf(n, m, p)) { printf("FAIL step_km %d\n", f); return 1; }
            if (cnt && (f != 2 || irreducible_bf())) { printf("FAIL t %lld: сводимых соседей %d, step_km %d\n", t, cnt, f); return 1; }
            if (!cnt && (f != 1 || !irreducible_bf())) { printf("FAIL t %lld: сводимых соседей нет, step_km %d\n", t, f); return 1; }
            if (!cnt && step_km(&a_, &b_) == 1) {  /* второй шаг без находки не должен вернуть схему S0 (шаг назад) */
                if (R == R0 && !memcmp(T, S0, sizeof(u64) * 3 * R0)) { printf("FAIL t %lld: шаг назад\n", t); return 1; }
                nobt++;
            }
            memcpy(T, S2, sizeof(u64) * 3 * R2); R = R2; walk_init();
        }
        printf("OK %d %d %d %ld %ld\n", states, red_nb, nobt, n_pair, n_gen);
        return 0;
    }
    return 2;
}
