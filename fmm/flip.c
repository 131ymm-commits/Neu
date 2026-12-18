/* FMM-01: блуждание по flip graph над Z2 с плюс-переходами — алгоритм 3 Arai–Ichikawa–Hukushima (arXiv 2312.16960, Alg. 1–3,
   Def. 4.1); flip и сведение — Kauers–Moosbauer (arXiv 2212.01175, Def. 4 и Def. 2), шаг KM с просмотром соседей — их Alg. 1.
   Правда — не здесь: каждую выданную схему проверяют fmm/scheme.py (два способа) и fmm/verify.py.
   Слагаемое — тройка битовых масок (a, b, c): бит i·m+j у a, j·p+k у b, i·p+k у c (n·m, m·p, n·p ≤ 64).
   Инвариант после каждой итерации: схема верна и несводима — нет нулевых множителей, и ни в одной группе слагаемых
   с общим множителем X множители другой позиции не линейно зависимы над Z2 (KM Def. 2).
   Переходы:
   - flip (KM Def. 4) по общему множителю в позиции s: x[o1] ^= y[o1]; y[o2] ^= x[o2]; упорядоченный (x, y) — обе роли;
   - сведение (KM Def. 2): в группе с общим X множители Y зависимы: Y_t = Σ_{i∈J} Y_i → Z_i ^= Z_t для i ∈ J, слагаемое t
     выпадает (ранг −1); частные случаи — два общих множителя (|J| = 1) и нулевой множитель (J пусто);
   - плюс (Arai, Def. 4.1), ранг +1 — fmm/flipcore.h, plus_once.
   Итерация t (Arai, Alg. 3, с random_search из Alg. 1):
   - walk 0 (равномерный): равномерно случайный упорядоченный flip среди всех пар с общим множителем (как randomflip в коде
     KM 2023, updated_code/tensor.cpp, и «Flip of S» у Arai, Alg. 1); walk 1 (KM): шаги 4–5 Alg. 1 KM — если какой-то flip
     даёт сводимую схему, сделать его, иначе равномерный flip, кроме повтора последнего (fmm/flipcore.h, step_km);
   - после flip — сведение, пока сводится (у Arai, Alg. 1 — одно сведение за итерацию, остаток каскада — на следующих,
     после очередного flip; у нас каскад сводится сразу, как в коде KM 2022; своё, названо);
   - счётчик l: 0 после итерации со сведением, иначе +1 (и в итерации без flip — у схемы нет соседей, Arai, Alg. 1, шаг 5);
     при l > L — плюс-переход и l = 0 (Arai, Alg. 3, шаги 6–13); потолка ранга и возврата к лучшей схеме нет, как у Arai.
     После плюса — сведение, пока сводится (своё: у Arai — на следующей итерации, после flip).
   Запуск: flip n m p seed steps L walk target seconds [init]
   - steps: T — число итераций (Arai, Alg. 3); итерации без flip идут в счёт, пока схема изолирована, они пропускаются
     пачкой до плюс-перехода (схема за них не меняется);
   - L: плюс-флаг Arai (итераций без сведения до плюс-перехода); 0 — без плюс-переходов (одно блуждание KM);
   - walk: 0 — равномерный flip, 1 — шаг KM с просмотром соседей;
   - тупик: при L = 0 у схемы нет ни одного flip — выход (схема больше не изменится);
   - target: остановка при ранге ≤ target (0 — нет); seconds: предел времени (0 — нет);
   - init: файл «R», затем R строк «a b c» (шестнадцатеричные); без него — школьная схема n·m·p. Начальная схема сводится,
     пока сводится (своё: в коде KM 2022 — одно сведение в начале каждого блуждания).
   Вывод: «B ранг flip секунды» при каждом новом лучшем (flip — сделанные к этому моменту); в конце
   «S лучший flips секунд итераций plus 0 reductions тупик» (шестое поле — бывший счёт возвратов к лучшей, их больше нет:
   поле оставлено, чтобы формат вывода не менялся), R строк лучшей схемы, затем «C ранг» и строки текущей схемы. */
#include "flipcore.h"

static u64 B[MAXR][3];
static int BR;
static double t0;

static int newbest(int target, long long flips) {   /* 1 — цель достигнута */
    if (R >= BR) return 0;
    memcpy(B, T, sizeof(u64) * 3 * R); BR = R;
    printf("B %d %lld %.3f\n", BR, flips, now() - t0); fflush(stdout);
    return target && BR <= target;
}

int main(int argc, char **argv) {
    if (argc < 10) { fprintf(stderr, "flip n m p seed steps L walk target seconds [init]\n"); return 2; }
    int n = atoi(argv[1]), m = atoi(argv[2]), p = atoi(argv[3]);
    u64 seed = strtoull(argv[4], 0, 10); long long steps = atoll(argv[5]), L = atoll(argv[6]);
    int walk = atoi(argv[7]), target = atoi(argv[8]); double secs = atof(argv[9]);
    if (n < 1 || m < 1 || p < 1 || n * m > 64 || m * p > 64 || n * p > 64) { fprintf(stderr, "формат вне 64 бит\n"); return 2; }
    if (walk != 0 && walk != 1) { fprintf(stderr, "walk: 0 или 1\n"); return 2; }
    if (L < 0 || steps < 0) { fprintf(stderr, "L, steps ≥ 0\n"); return 2; }
    seed_rng(seed);
    if (argc > 10) { if (!load(argv[10])) { fprintf(stderr, "init?\n"); return 2; } } else standard(n, m, p);
    full_reduce(); walk_init();
    memcpy(B, T, sizeof(u64) * 3 * R); BR = R;
    t0 = now(); printf("B %d 0 0\n", BR); fflush(stdout);
    long long it = 0, flips = 0, plus = 0, l = 0, tick = 0; int stuck = 0;
    while (it < steps) {
        if ((++tick & 0xFFF) == 0 && secs > 0 && now() - t0 > secs) break;
        it++;
        int before = R, f = iterate(walk);
        if (f) flips++;
        else if (L == 0) { stuck = 1; break; }
        if (R < before) l = 0; else l++;
        if (!f && l <= L) {   /* схема изолирована: до плюс-перехода она не меняется — пропустить эти итерации пачкой */
            long long d = L + 1 - l;
            if (it + d > steps) { it = steps; break; }
            it += d; l += d;
        }
        if (newbest(target, flips)) break;
        if (L > 0 && l > L) {
            if (plus_once()) plus++;
            l = 0;
            if (newbest(target, flips)) break;   /* плюс и каскад сведений могут дать ранг ниже лучшего */
        }
    }
    printf("S %d %lld %.3f %lld %lld 0 %lld %d\n", BR, flips, now() - t0, it, plus, nred, stuck);
    dump(B, BR);
    printf("C %d\n", R); dump(T, R);
    return 0;
}
