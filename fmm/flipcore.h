/* FMM-01: общая часть перебора по flip graph над Z2 (fmm/flip.c — одно блуждание с плюс-переходами, fmm/pool.c — алгоритм 2 KM).
   Определения переходов и инвариант — в шапке fmm/flip.c. */
#ifndef FLIPCORE_H
#define FLIPCORE_H
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

typedef uint64_t u64;
#define MAXR 4096
#define MAXG 64
static u64 T[MAXR][3];
static int R;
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


/* Один flip: случайное слагаемое и позиция, партнёр с тем же множителем, случайная роль. Возвращает 1, если flip сделан. */
static int flip_once(void) {
    int i = rndn(R), s = rndn(3), c = 0; u64 v = T[i][s];
    for (int j = 0; j < R; j++) if (j != i && T[j][s] == v) cand[c++] = j;
    if (!c) return 0;
    int j = cand[rndn(c)];
    if (rnd() & 1) { int x = i; i = j; j = x; }
    int o1 = s == 0 ? 1 : 0, o2 = s == 2 ? 1 : 2;
    T[i][o1] ^= T[j][o1]; T[j][o2] ^= T[i][o2];
    if (touched(i, j)) full_reduce();
    return 1;
}

/* Плюс-переход (Arai, Def. 4.1) на случайной паре без общих множителей; 1 — сделан. */
__attribute__((unused)) static int plus_once(void) {
    if (R + 1 >= MAXR) return 0;
    for (int k = 0; k < 256; k++) {
        int a = rndn(R), b = rndn(R);
        if (a == b || T[a][0] == T[b][0] || T[a][1] == T[b][1] || T[a][2] == T[b][2]) continue;
        int x = rndn(3), y = (x + 1 + rndn(2)) % 3, z = 3 - x - y;  /* роли α, β, γ */
        u64 ai = T[a][x], bi = T[a][y], ci = T[a][z], aj = T[b][x], bj = T[b][y], cj = T[b][z];
        T[a][x] = ai; T[a][y] = bi ^ bj; T[a][z] = ci;
        T[b][x] = ai; T[b][y] = bj;      T[b][z] = cj ^ ci;
        T[R][x] = aj ^ ai; T[R][y] = bj; T[R][z] = cj; R++;
        full_reduce();
        return 1;
    }
    return 0;
}

static void standard(int n, int m, int p) {
    R = 0;
    for (int i = 0; i < n; i++) for (int j = 0; j < m; j++) for (int k = 0; k < p; k++) {
        T[R][0] = 1ULL << (i * m + j); T[R][1] = 1ULL << (j * p + k); T[R][2] = 1ULL << (i * p + k); R++; }
}

static int load(const char *path) {
    FILE *f = fopen(path, "r"); if (!f || fscanf(f, "%d", &R) != 1 || R < 1 || R >= MAXR) return 0;
    for (int r = 0; r < R; r++) if (fscanf(f, "%lx %lx %lx", &T[r][0], &T[r][1], &T[r][2]) != 3) return 0;
    fclose(f); return 1;
}

static void dump(u64 (*S)[3], int r) { for (int k = 0; k < r; k++) printf("%lx %lx %lx\n", S[k][0], S[k][1], S[k][2]); }
#endif
