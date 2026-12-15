/* FMM-01: блуждание по flip graph над Z2 — Kauers–Moosbauer, arXiv 2212.01175 (Def. 2 — сведение, Def. 4 — flip, Alg. 1)
   с плюс-переходом Arai–Ichikawa–Hukushima, arXiv 2312.16960 (Def. 4.1, Alg. 3).
   Правда — не здесь: каждую выданную схему проверяют fmm/scheme.py (два способа) и fmm/verify.py.
   Слагаемое — тройка битовых масок (a, b, c): бит i·m+j у a, j·p+k у b, i·p+k у c (n·m, m·p, n·p ≤ 64).
   Инвариант после каждого шага: схема не сводима — нет нулевых множителей, и ни в одной группе слагаемых
   с общим множителем X два других множителя (каждый по отдельности) не линейно зависимы над Z2.
   Переходы:
   - flip (Def. 4) по общему множителю в позиции s: x[o1] ^= y[o1]; y[o2] ^= x[o2]; обе роли — случайным обменом x и y;
   - сведение (Def. 2): в группе с общим X множители Y зависимы: Y_t = Σ_{i∈J} Y_i → Z_i ^= Z_t для i ∈ J, слагаемое t выпадает (ранг −1);
     частные случаи — два общих множителя (|J| = 1) и нулевой множитель (J пусто);
   - плюс (Def. 4.1, роли α, β, γ — случайная перестановка позиций; нужно α_i≠α_j, β_i≠β_j, γ_i≠γ_j), ранг +1:
     α_i⊗β_i⊗γ_i + α_j⊗β_j⊗γ_j → α_i⊗(β_i+β_j)⊗γ_i + α_i⊗β_j⊗(γ_j+γ_i) + (α_j+α_i)⊗β_j⊗γ_j.
   Запуск: flip n m p seed steps L plusmax target seconds [init]
   - steps: предел длины пути — числа сделанных flip (как «длина пути» у Kauers–Moosbauer); попытка без партнёра — не шаг;
   - L: flip без нового лучшего до плюс-перехода (если ранг < лучший + plusmax) или до возврата к лучшей схеме
     (если ранг выше лучшего); plusmax 0 — без плюс-переходов (как у Kauers–Moosbauer);
   - тупик: 10^7 попыток подряд без flip — выход (у схемы нет соседей);
   - target: остановка при ранге ≤ target (0 — нет); seconds: предел времени (0 — нет);
   - init: файл «R», затем R строк «a b c» (шестнадцатеричные); без него — школьная схема n·m·p.
   Вывод: «B ранг flip секунды» при каждом новом лучшем; в конце «S лучший flips секунд попыток plus reverts reductions тупик»,
   R строк лучшей схемы, затем «C ранг» и строки текущей схемы (проверка всего пути, а не только лучшей точки). */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

typedef uint64_t u64;
#define MAXR 4096
#define MAXG 64
static u64 T[MAXR][3], B[MAXR][3];
static int R, BR;
static long long nred = 0;

static u64 st[4];
static inline u64 rotl(u64 x, int k) { return (x << k) | (x >> (64 - k)); }
static u64 rnd(void) { /* xoshiro256** */
    u64 r = rotl(st[1] * 5, 7) * 9, t = st[1] << 17;
    st[2] ^= st[0]; st[3] ^= st[1]; st[1] ^= st[2]; st[0] ^= st[3]; st[2] ^= t; st[3] = rotl(st[3], 45);
    return r;
}
static void seed_rng(u64 s) { /* splitmix64 */
    for (int i = 0; i < 4; i++) { u64 z = (s += 0x9E3779B97F4A7C15ULL); z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
        z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL; st[i] = z ^ (z >> 31); }
}
static inline int rndn(int n) { return (int)(((unsigned __int128)rnd() * (u64)n) >> 64); }
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + 1e-9 * t.tv_nsec; }

static void del(int k) { R--; if (k != R) { T[k][0] = T[R][0]; T[k][1] = T[R][1]; T[k][2] = T[R][2]; } }

/* Зависимость множителей позиции y у слагаемых g[0..cnt): исключение Гаусса над Z2 с учётом сочетаний.
   Возвращает 1 и (comb, t): Σ_{k∈comb} Y_{g[k]} = 0, t ∈ comb — последний добавленный. */
static int dependent(const int *g, int cnt, int y, u64 *comb, int *t) {
    u64 bv[64], bc[64], have = 0;
    for (int k = 0; k < cnt; k++) {
        u64 v = T[g[k]][y], c = 1ULL << k;
        while (v) {
            int b = 63 - __builtin_clzll(v);
            if (!((have >> b) & 1)) { bv[b] = v; bc[b] = c; have |= 1ULL << b; break; }
            v ^= bv[b]; c ^= bc[b];
        }
        if (!v) { *comb = c; *t = k; return 1; }
    }
    return 0;
}

/* Группа слагаемых с множителем v в позиции x; если сводима — свести (apply) и вернуть 1. */
static int group(int x, u64 v, int apply) {
    int g[MAXG], cnt = 0;
    for (int j = 0; j < R && cnt < MAXG; j++) if (T[j][x] == v) g[cnt++] = j;
    if (cnt < 2) return 0;
    for (int y = 0; y < 3; y++) {
        if (y == x) continue;
        int z = 3 - x - y; u64 comb; int t;
        if (!dependent(g, cnt, y, &comb, &t)) continue;
        if (!apply) return 1;
        for (int k = 0; k < cnt; k++) if (k != t && ((comb >> k) & 1)) T[g[k]][z] ^= T[g[t]][z];
        del(g[t]); nred++;
        return 1;
    }
    return 0;
}

/* Сводить, пока сводится (после находки — полный проход). */
static int full_reduce(void) {
    int any = 0, again = 1;
    while (again) {
        again = 0;
        for (int k = 0; k < R; k++) if (!T[k][0] || !T[k][1] || !T[k][2]) { del(k); nred++; any = again = 1; break; }
        if (again) continue;
        for (int x = 0; x < 3 && !again; x++)
            for (int k = 0; k < R; k++) if (group(x, T[k][x], 1)) { any = again = 1; break; }
    }
    return any;
}

/* Быстрая проверка после flip: только группы двух изменённых слагаемых. */
static int touched(int i, int j) {
    for (int x = 0; x < 3; x++) {
        if (!T[i][x] || !T[j][x]) return 1;
        if (group(x, T[i][x], 0)) return 1;
        if (T[j][x] != T[i][x] && group(x, T[j][x], 0)) return 1;
    }
    return 0;
}

static int cand[MAXR];

static void dump(u64 (*S)[3], int r) { for (int k = 0; k < r; k++) printf("%lx %lx %lx\n", S[k][0], S[k][1], S[k][2]); }

int main(int argc, char **argv) {
    if (argc < 10) { fprintf(stderr, "flip n m p seed steps L plusmax target seconds [init]\n"); return 2; }
    int n = atoi(argv[1]), m = atoi(argv[2]), p = atoi(argv[3]);
    u64 seed = strtoull(argv[4], 0, 10); long long steps = atoll(argv[5]), L = atoll(argv[6]);
    int plusmax = atoi(argv[7]), target = atoi(argv[8]); double secs = atof(argv[9]);
    if (n < 1 || m < 1 || p < 1 || n * m > 64 || m * p > 64 || n * p > 64) { fprintf(stderr, "формат вне 64 бит\n"); return 2; }
    seed_rng(seed);
    if (argc > 10) {
        FILE *f = fopen(argv[10], "r"); if (!f || fscanf(f, "%d", &R) != 1 || R < 1 || R >= MAXR) { fprintf(stderr, "init?\n"); return 2; }
        for (int r = 0; r < R; r++) if (fscanf(f, "%lx %lx %lx", &T[r][0], &T[r][1], &T[r][2]) != 3) { fprintf(stderr, "init?\n"); return 2; }
        fclose(f);
    } else {
        R = 0;
        for (int i = 0; i < n; i++) for (int j = 0; j < m; j++) for (int k = 0; k < p; k++) {
            T[R][0] = 1ULL << (i * m + j); T[R][1] = 1ULL << (j * p + k); T[R][2] = 1ULL << (i * p + k); R++; }
    }
    full_reduce();
    memcpy(B, T, sizeof(u64) * 3 * R); BR = R;
    double t0 = now(); printf("B %d 0 0\n", BR); fflush(stdout);
    long long tries = 0, since = 0, flips = 0, plus = 0, reverts = 0, idle = 0; int stuck = 0;
    while (flips < steps) {
        tries++;
        if ((tries & 0xFFFF) == 0 && secs > 0 && now() - t0 > secs) break;
        if (R < 2) break;
        if (++idle > 10000000LL) { stuck = 1; break; }
        int i = rndn(R), s = rndn(3), c = 0; u64 v = T[i][s];
        for (int j = 0; j < R; j++) if (j != i && T[j][s] == v) cand[c++] = j;
        if (c) {
            int j = cand[rndn(c)];
            if (rnd() & 1) { int x = i; i = j; j = x; }
            int o1 = s == 0 ? 1 : 0, o2 = s == 2 ? 1 : 2;
            T[i][o1] ^= T[j][o1]; T[j][o2] ^= T[i][o2]; flips++; since++; idle = 0;
            if (touched(i, j)) full_reduce();
        }
        if (since > L) {
            since = 0;
            if (plusmax > 0 && R < BR + plusmax && R + 1 < MAXR) {
                for (int k = 0; k < 256; k++) {
                    int a = rndn(R), b = rndn(R);
                    if (a == b || T[a][0] == T[b][0] || T[a][1] == T[b][1] || T[a][2] == T[b][2]) continue;
                    int x = rndn(3), y = (x + 1 + rndn(2)) % 3, z = 3 - x - y;  /* роли α, β, γ */
                    u64 ai = T[a][x], bi = T[a][y], ci = T[a][z], aj = T[b][x], bj = T[b][y], cj = T[b][z];
                    T[a][x] = ai; T[a][y] = bi ^ bj; T[a][z] = ci;
                    T[b][x] = ai; T[b][y] = bj;      T[b][z] = cj ^ ci;
                    T[R][x] = aj ^ ai; T[R][y] = bj; T[R][z] = cj; R++;
                    plus++;
                    full_reduce();
                    break;
                }
            } else if (R > BR) { memcpy(T, B, sizeof(u64) * 3 * BR); R = BR; reverts++; }
        }
        if (R < BR) {
            memcpy(B, T, sizeof(u64) * 3 * R); BR = R; since = 0;
            printf("B %d %lld %.3f\n", BR, flips, now() - t0); fflush(stdout);
            if (target && BR <= target) break;
        }
    }
    printf("S %d %lld %.3f %lld %lld %lld %lld %d\n", BR, flips, now() - t0, tries, plus, reverts, nred, stuck);
    dump(B, BR);
    printf("C %d\n", R); dump(T, R);
    return 0;
}
