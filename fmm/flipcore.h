/* FMM-01: общая часть перебора по flip graph над Z2 (fmm/flip.c — одно блуждание с плюс-переходами, fmm/pool.c — алгоритм 2 KM).
   Переходы, их источники и отличия от источников — в шапке fmm/flip.c; инвариант — там же.
   Правка после раунда 1 проверяющего (находки 3, 4, 7): шаг KM с просмотром соседей (step_km), равномерный flip по парам
   (step_fast), одно сведение за событие (reduce_one, как reduce() в коде KM), плюс-переход без потолка и без возврата. */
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

/* Группа слагаемых с множителем v в позиции x; если сводима — свести (apply) и вернуть 1 (KM Def. 2: Y_t = Σ_{i∈J} Y_i →
   Z_i ^= Z_t для i ∈ J, слагаемое t выпадает). */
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

/* Одно сведение (ранг −1), как reduce() в коде KM 2022 (code/scheme.cpp: выход после первого сведения): слагаемое с нулевым
   множителем, иначе первая сводимая группа в порядке x = 0, 1, 2 и слагаемых. 1 — сведено. */
static int reduce_one(void) {
    for (int k = 0; k < R; k++) if (!T[k][0] || !T[k][1] || !T[k][2]) { del(k); nred++; return 1; }
    for (int x = 0; x < 3; x++)
        for (int k = 0; k < R; k++) if (group(x, T[k][x], 1)) return 1;
    return 0;
}

/* Сводить, пока сводится (каскад — подряд, без flip между сведениями; так же в коде KM 2022: следующий вызов randompath
   начинается с reduce() до первого flip). */
static int full_reduce(void) { int any = 0; while (reduce_one()) any = 1; return any; }

/* ---------- списки пар с общим множителем (для равномерного выбора flip и перебора соседей) ---------- */
static int *PP[3]; static long NP[3], PCAP[3];
static inline void pair_push(int s, int i, int j) {
    if (NP[s] + 1 > PCAP[s]) { PCAP[s] = PCAP[s] ? 2 * PCAP[s] : 1024; PP[s] = realloc(PP[s], sizeof(int) * 2 * PCAP[s]);
        if (!PP[s]) { fprintf(stderr, "нет памяти\n"); exit(2); } }
    PP[s][2 * NP[s]] = i; PP[s][2 * NP[s] + 1] = j; NP[s]++;
}
static void pairs_rebuild(void) {
    for (int s = 0; s < 3; s++) { NP[s] = 0; for (int i = 0; i < R; i++) for (int j = i + 1; j < R; j++) if (T[i][s] == T[j][s]) pair_push(s, i, j); }
}
static void pairs_update(int s, int i) {   /* у слагаемого i сменился множитель в позиции s */
    for (long k = 0; k < NP[s]; ) {
        if (PP[s][2 * k] == i || PP[s][2 * k + 1] == i) { NP[s]--; PP[s][2 * k] = PP[s][2 * NP[s]]; PP[s][2 * k + 1] = PP[s][2 * NP[s] + 1]; }
        else k++;
    }
    for (int k = 0; k < R; k++) if (k != i && T[k][s] == T[i][s]) pair_push(s, i, k);
}

/* ---------- хеш множителей по позициям: цепочки слагаемых по корзине (для быстрой проверки групп) ---------- */
#define HB 16384
static int HH[3][HB], HN[3][MAXR];
static inline unsigned hbin(u64 v) { v ^= v >> 33; v *= 0xff51afd7ed558ccdULL; v ^= v >> 33; return (unsigned)(v & (HB - 1)); }
static void hash_rebuild(void) {
    for (int x = 0; x < 3; x++) { for (int b = 0; b < HB; b++) HH[x][b] = -1; for (int i = 0; i < R; i++) { unsigned b = hbin(T[i][x]); HN[x][i] = HH[x][b]; HH[x][b] = i; } }
}
static void hash_move(int x, int i, u64 oldv) {   /* у слагаемого i в позиции x множитель был oldv, стал T[i][x] */
    unsigned b = hbin(oldv); int *pp = &HH[x][b];
    while (*pp != i) pp = &HN[x][*pp];
    *pp = HN[x][i];
    b = hbin(T[i][x]); HN[x][i] = HH[x][b]; HH[x][b] = i;
}
/* Сводима ли группа с множителем v в позиции x (как group(x, v, 0), члены группы — из цепочки хеша). */
static int group_h(int x, u64 v) {
    int g[MAXG], cnt = 0;
    for (int k = HH[x][hbin(v)]; k >= 0 && cnt < MAXG; k = HN[x][k]) if (T[k][x] == v) g[cnt++] = k;
    if (cnt < 2) return 0;
    for (int y = 0; y < 3; y++) { if (y == x) continue; u64 comb; int t; if (dependent(g, cnt, y, &comb, &t)) return 1; }
    return 0;
}
/* Сводима ли схема после flip слагаемых i и j, если до flip была несводима: нулевые множители и группы, где есть i или j
   (группы, из которых i или j ушли, сводимыми стать не могут — подмножество независимого множества независимо). */
static int touched_h(int i, int j) {
    for (int x = 0; x < 3; x++) {
        if (!T[i][x] || !T[j][x]) return 1;
        if (group_h(x, T[i][x])) return 1;
        if (T[j][x] != T[i][x] && group_h(x, T[j][x])) return 1;
    }
    return 0;
}

/* ---------- flip (KM Def. 4) и блуждания ---------- */
static int kl_i = -1, kl_j = -1, kl_s = -1;   /* последний flip шага KM: повтор flip — шаг назад (flip — инволюция) */
/* Готовность к блужданию: списки пар и хеш по текущей схеме. Вызывать после любой правки T вне flip_do. */
static void walk_init(void) { pairs_rebuild(); hash_rebuild(); kl_i = kl_j = kl_s = -1; }

/* Упорядоченный flip (a, b) по общему множителю в позиции s: a[o1] ^= b[o1]; b[o2] ^= a[o2]. */
static inline void flip_raw(int a, int b, int s) {
    int o1 = s == 0 ? 1 : 0, o2 = s == 2 ? 1 : 2;
    T[a][o1] ^= T[b][o1]; T[b][o2] ^= T[a][o2];
}
static void flip_do(int a, int b, int s) {   /* flip с обновлением списков пар и хеша */
    int o1 = s == 0 ? 1 : 0, o2 = s == 2 ? 1 : 2;
    u64 va = T[a][o1], vb = T[b][o2];
    flip_raw(a, b, s);
    pairs_update(o1, a); pairs_update(o2, b); hash_move(o1, a, va); hash_move(o2, b, vb);
}

/* Равномерный упорядоченный flip: пара — равномерно из всех пар с общим множителем (три позиции вместе), направление — монетой.
   Так в коде KM 2023 (updated_code/tensor.cpp: randomflip) и у Arai (2312.16960, Alg. 1, шаг 3: «Flip of S»).
   0 — пар нет; 1 — flip сделан, (*pa, *pb) — его слагаемые. */
static int step_fast(int *pa, int *pb) {
    long tot = NP[0] + NP[1] + NP[2];
    if (!tot) return 0;
    long r = (long)rndn((int)tot); int s = 0;
    while (r >= NP[s]) { r -= NP[s]; s++; }
    int i = PP[s][2 * r], j = PP[s][2 * r + 1];
    if (rnd() & 1) { int x = i; i = j; j = x; }
    flip_do(i, j, s); *pa = i; *pb = j;
    return 1;
}

/* Шаг KM (2212.01175, Alg. 1, шаги 4–5; код KM 2022, code/randompath.cpp): перебрать все упорядоченные flip; если после
   какого-то схема сводима — сделать его (у нас — равномерно случайный из таких; у KM в коде — первый в порядке хеш-таблицы,
   в статье выбор не задан); иначе — равномерный упорядоченный flip, кроме повтора последнего (в коде KM — while (f == lastFlip);
   в статье — «randomly selected neighbour»). 0 — нет flip; 1 — flip; 2 — flip в сводимую схему. */
static int *kf = 0, *kr = 0; static long kcap = 0;
static int step_km(int *pa, int *pb) {
    long nf = 0, nr = 0;
    for (int s = 0; s < 3; s++)
        for (long q = 0; q < NP[s]; q++)
            for (int d = 0; d < 2; d++) {
                int a = PP[s][2 * q + d], b = PP[s][2 * q + 1 - d], o1 = s == 0 ? 1 : 0, o2 = s == 2 ? 1 : 2;
                if (nf + 1 > kcap) { kcap = kcap ? 2 * kcap : 4096; kf = realloc(kf, sizeof(int) * 3 * kcap); kr = realloc(kr, sizeof(int) * kcap);
                    if (!kf || !kr) { fprintf(stderr, "нет памяти\n"); exit(2); } }
                kf[3 * nf] = a; kf[3 * nf + 1] = b; kf[3 * nf + 2] = s;
                u64 va = T[a][o1], vb = T[b][o2];
                flip_raw(a, b, s); hash_move(o1, a, va); hash_move(o2, b, vb);
                int red = touched_h(a, b);
                u64 wa = T[a][o1], wb = T[b][o2];
                flip_raw(a, b, s); hash_move(o1, a, wa); hash_move(o2, b, wb);
                if (red) kr[nr++] = (int)nf;
                nf++;
            }
    if (!nf) return 0;
    long k; int hit = 0;
    if (nr) { k = kr[rndn((int)nr)]; hit = 1; }
    else { k = rndn((int)nf); if (nf > 1) while (kf[3 * k] == kl_i && kf[3 * k + 1] == kl_j && kf[3 * k + 2] == kl_s) k = rndn((int)nf); }
    int a = kf[3 * k], b = kf[3 * k + 1], s = kf[3 * k + 2];
    flip_do(a, b, s); kl_i = a; kl_j = b; kl_s = s; *pa = a; *pb = b;
    return 1 + hit;
}

/* Итерация одиночного блуждания (fmm/flip.c): flip (kind 0 — step_fast, 1 — step_km), затем сведение, пока сводится.
   Схема перед итерацией несводима (инвариант), поэтому шаг 3 Alg. 1 KM («S сводима — свести») здесь не встречается.
   0 — нет ни одного flip (схема изолирована); 1 — flip; 2 — flip и сведение. После сведения — walk_init(). */
__attribute__((unused)) static int iterate(int kind) {
    int a, b, f = kind ? step_km(&a, &b) : step_fast(&a, &b);
    if (!f) return 0;
    if (touched_h(a, b)) { full_reduce(); walk_init(); return 2; }
    return 1;
}

/* Плюс-переход (Arai, 2312.16960, Def. 4.1) на случайной паре без общих множителей (α_i≠α_j, β_i≠β_j, γ_i≠γ_j), роли α, β, γ —
   случайная перестановка позиций; ранг +1:
   α_i⊗β_i⊗γ_i + α_j⊗β_j⊗γ_j → α_i⊗(β_i+β_j)⊗γ_i + α_i⊗β_j⊗(γ_j+γ_i) + (α_j+α_i)⊗β_j⊗γ_j.
   Затем сведение, пока сводится (своё: у Arai, Alg. 3, сведение — на следующей итерации, после flip), и walk_init().
   Пара ищется 256 случайными попытками; 1 — сделан, 0 — не нашлось пары. */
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
        full_reduce(); walk_init();
        return 1;
    }
    return 0;
}

/* Алгоритм 1 KM (2212.01175) для пула (fmm/pool.c): до ell шагов step_km. Шаг 3 — схема сводима: одно сведение и выход
   (в коде KM — reduce() в начале randompath, до шага 1; у нас так же); шаг 1 — нет соседей: ⊥; шаг 4 — сводимый сосед:
   flip, одно сведение, выход. Возврат: число шагов (в T — схема ранга на 1 ниже, возможно ещё сводимая — её сведёт
   следующий уровень, как у KM) или −1 (⊥), −2 (вышло время, deadline > 0). *flips += сделанные flip. */
__attribute__((unused)) static long long km_alg1(long long ell, long long *flips, double deadline) {
    if (reduce_one()) return 0;
    walk_init();
    for (long long i = 1; i <= ell; i++) {
        if (deadline > 0 && (i & 0x3FF) == 0 && now() > deadline) return -2;
        int a, b, f = step_km(&a, &b);
        if (!f) return -1;
        (*flips)++;
        if (f == 2) { reduce_one(); return i; }
    }
    return -1;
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
