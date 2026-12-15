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
#include "flipcore.h"

static u64 B[MAXR][3];
static int BR;

int main(int argc, char **argv) {
    if (argc < 10) { fprintf(stderr, "flip n m p seed steps L plusmax target seconds [init]\n"); return 2; }
    int n = atoi(argv[1]), m = atoi(argv[2]), p = atoi(argv[3]);
    u64 seed = strtoull(argv[4], 0, 10); long long steps = atoll(argv[5]), L = atoll(argv[6]);
    int plusmax = atoi(argv[7]), target = atoi(argv[8]); double secs = atof(argv[9]);
    if (n < 1 || m < 1 || p < 1 || n * m > 64 || m * p > 64 || n * p > 64) { fprintf(stderr, "формат вне 64 бит\n"); return 2; }
    seed_rng(seed);
    if (argc > 10) { if (!load(argv[10])) { fprintf(stderr, "init?\n"); return 2; } } else standard(n, m, p);
    full_reduce();
    memcpy(B, T, sizeof(u64) * 3 * R); BR = R;
    double t0 = now(); printf("B %d 0 0\n", BR); fflush(stdout);
    long long tries = 0, since = 0, flips = 0, plus = 0, reverts = 0, idle = 0; int stuck = 0;
    while (flips < steps) {
        tries++;
        if ((tries & 0xFFFF) == 0 && secs > 0 && now() - t0 > secs) break;
        if (R < 2) break;
        if (++idle > 10000000LL) { stuck = 1; break; }
        int before = R;
        if (flip_once()) { flips++; since++; idle = 0; }
        if (R < before) since = 0;  /* сведение — счёт L заново (Arai, Alg. 3: l = 0 после сведения) */
        if (since > L) {
            since = 0;
            if (plusmax > 0 && R < BR + plusmax) { if (plus_once()) plus++; }
            else if (R > BR) { memcpy(T, B, sizeof(u64) * 3 * BR); R = BR; reverts++; }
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
