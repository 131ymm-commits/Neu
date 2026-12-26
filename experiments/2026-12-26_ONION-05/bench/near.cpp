// ONION-05: поиск похожих функций и выравнивание пар. Функция - ряд слов кода (номера uint32), похожесть = 1 - Левенштейн / длина большей.
//   near find  ВХОД РЁБРА K MINSIM DFMAX Q  - для каждой функции до K лучших кандидатов в каждой программе (по редким четвёркам слов), точная похожесть
//   near align ВХОД ПАРЫ ВЫХОД              - для пар: совпало, заменено, вставлено, потеряно слов
// ВХОД: int64 F, P, N; int32 программа[F]; int64 начало[F+1]; uint32 слова[N]. РЁБРА: (int32 a, int32 b, float похожесть). ПАРЫ: (int32 a, int32 b).
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <unordered_map>
#include <vector>
#include <omp.h>
using namespace std;
typedef uint64_t u64; typedef int64_t i64; typedef uint32_t u32;
static i64 F, P, N; static vector<int32_t> prog; static vector<i64> off; static vector<u32> tok;

static void rd(void* p, size_t s, size_t n, FILE* f) { if (n && fread(p, s, n, f) != n) { fprintf(stderr, "короткий файл\n"); exit(2); } }
static void load(const char* fn) {
  FILE* f = fopen(fn, "rb"); if (!f) { fprintf(stderr, "нет %s\n", fn); exit(2); }
  rd(&F, 8, 1, f); rd(&P, 8, 1, f); rd(&N, 8, 1, f); prog.resize(F); off.resize(F + 1); tok.resize(N);
  rd(prog.data(), 4, F, f); rd(off.data(), 8, F + 1, f); rd(tok.data(), 4, N, f); fclose(f);
}
static const int LONGEST = 20000;   // функции длиннее не сравниваются (tools.MAXW): это таблицы внутри функций, а память растёт как квадрат длины
static inline u64 mix(u64 h, u64 x) { h ^= x + 0x9E3779B97F4A7C15ull + (h << 6) + (h >> 2); h *= 0xBF58476D1CE4E5B9ull; return h ^ (h >> 31); }

// Расстояние Левенштейна, битовая запись Майерса и Хиюрё блоками по 64
struct Pattern {
  int m = 0, W = 0; vector<u32> key; vector<int> val, at; u32 mask = 0; vector<u64> peq; vector<u64> VP, VN;
  void set(const u32* p, int len) {
    m = len; W = (m + 63) / 64; u32 cap = 16; while (cap < (u32)m * 2) cap <<= 1; mask = cap - 1; key.assign(cap, 0); val.assign(cap, -1); at.resize(m); int k = 0;
    for (int i = 0; i < m; i++) { u32 h = (p[i] * 2654435761u) & mask; while (val[h] >= 0 && key[h] != p[i]) h = (h + 1) & mask; if (val[h] < 0) { key[h] = p[i]; val[h] = k++; } at[i] = val[h]; }
    peq.assign((size_t)W * k, 0); for (int i = 0; i < m; i++) peq[(size_t)at[i] * W + i / 64] |= 1ull << (i % 64);   // место - только под разные слова
  }
  int dist(const u32* t, int n) {
    if (!m) return n; VP.assign(W, ~0ull); VN.assign(W, 0); int score = m; const int last = (m - 1) % 64;
    for (int j = 0; j < n; j++) {
      u32 h = (t[j] * 2654435761u) & mask; while (val[h] >= 0 && key[h] != t[j]) h = (h + 1) & mask; const u64* pe = val[h] >= 0 ? &peq[(size_t)val[h] * W] : nullptr; u64 pc = 1, mc = 0;
      for (int b = 0; b < W; b++) {
        u64 Eq = pe ? pe[b] : 0, Pv = VP[b], Mv = VN[b], Xv = Eq | Mv; Eq |= mc; u64 Xh = (((Eq & Pv) + Pv) ^ Pv) | Eq, Ph = Mv | ~(Xh | Pv), Mh = Pv & Xh;
        if (b == W - 1) score += (int)((Ph >> last) & 1) - (int)((Mh >> last) & 1);
        u64 po = Ph >> 63, mo = Mh >> 63; Ph = (Ph << 1) | pc; Mh = (Mh << 1) | mc; VP[b] = Mh | ~(Xv | Ph); VN[b] = Ph & Xv; pc = po; mc = mo;
      }
    }
    return score;
  }
};

static int find(const char* out, int K, float minsim, int dfmax, int Q) {
  // Четвёрки слов собираются в PASS проходов по старшим разрядам: на сотне миллионов слов разом они заняли бы больше 5 ГБ.
  const int S = 4, B = 256, PASS = 8, W = B / PASS; const size_t KEEP = 4 * (size_t)Q; int T = omp_get_max_threads();
  vector<i64> post0(1, 0); vector<int32_t> post; vector<vector<pair<int32_t, int32_t>>> has(F); i64 kept = 0, once = 0, often = 0;
  auto rare = [&](vector<pair<int32_t, int32_t>>& h, size_t q) { if (h.size() > q) { nth_element(h.begin(), h.begin() + q, h.end()); h.resize(q); } };   // Q самых редких; лишние отбрасываются по ходу, на ответ это не влияет
  for (int pass = 0; pass < PASS; pass++) {
    vector<vector<pair<u64, int32_t>>> bucket(W); vector<vector<vector<pair<u64, int32_t>>>> loc(T, vector<vector<pair<u64, int32_t>>>(W));
    #pragma omp parallel for schedule(dynamic, 256)
    for (i64 f = 0; f < F; f++) {
      i64 n = off[f + 1] - off[f]; if (n < S || n > LONGEST) continue; vector<u64> h; const u32* t = &tok[off[f]];
      for (i64 i = 0; i + S <= n; i++) { u64 x = 1469598103934665603ull; for (int j = 0; j < S; j++) x = mix(x, t[i + j]); if ((int)(x >> 56) / W == pass) h.push_back(x); }
      sort(h.begin(), h.end()); h.erase(unique(h.begin(), h.end()), h.end()); auto& L = loc[omp_get_thread_num()]; for (u64 x : h) L[(x >> 56) - pass * W].push_back({x, (int32_t)f});
    }
    #pragma omp parallel for schedule(dynamic, 1)
    for (int b = 0; b < W; b++) { size_t z = 0; for (auto& L : loc) z += L[b].size(); bucket[b].reserve(z); for (auto& L : loc) { bucket[b].insert(bucket[b].end(), L[b].begin(), L[b].end()); vector<pair<u64, int32_t>>().swap(L[b]); } sort(bucket[b].begin(), bucket[b].end()); }
    for (int b = 0; b < W; b++) {
      auto& v = bucket[b];
      for (size_t i = 0; i < v.size();) { size_t j = i; while (j < v.size() && v[j].first == v[i].first) j++; i64 df = j - i;
        if (df < 2) once++; else if (df > dfmax) often++; else { int32_t id = (int32_t)post0.size() - 1; for (size_t k = i; k < j; k++) { post.push_back(v[k].second); auto& h = has[v[k].second]; h.push_back({(int32_t)df, id}); if (h.size() >= KEEP) rare(h, Q); } post0.push_back(post.size()); kept++; }
        i = j; }
      vector<pair<u64, int32_t>>().swap(v);
    }
  }
  i64 huge = 0, hw = 0; for (i64 f = 0; f < F; f++) if (off[f + 1] - off[f] > LONGEST) huge++, hw += off[f + 1] - off[f]; fprintf(stderr, "длиннее %d слов и не сравнивались: функций %lld, слов %lld\n", LONGEST, (long long)huge, (long long)hw);
  fprintf(stderr, "функций %lld, слов %lld, четвёрок: один раз %lld, взято %lld, слишком частых %lld\n", (long long)F, (long long)N, (long long)once, (long long)kept, (long long)often);
  #pragma omp parallel for schedule(dynamic, 1024)
  for (i64 f = 0; f < F; f++) { auto& h = has[f]; rare(h, Q); sort(h.begin(), h.end()); h.shrink_to_fit(); }
  struct Edge { int32_t a, b; float s; }; vector<vector<Edge>> res(omp_get_max_threads()); i64 pairs = 0;
  #pragma omp parallel reduction(+ : pairs)
  {
    vector<float> score(F, 0.f); vector<int32_t> seen; Pattern pat; auto& R = res[omp_get_thread_num()];
    #pragma omp for schedule(dynamic, 64)
    for (i64 a = 0; a < F; a++) {
      seen.clear();
      i64 cost = 0;   // самые редкие четвёрки идут первыми; больше 20 000 соседей на функцию не просматривается
      for (auto& d : has[a]) { if ((cost += d.first) > 20000 && cost > d.first) break; float w = log((float)F / d.first) + 1.f; for (i64 k = post0[d.second]; k < post0[d.second + 1]; k++) { int32_t b = post[k]; if (b == a) continue; if (score[b] == 0.f) seen.push_back(b); score[b] += w; } }
      if (seen.empty()) continue;
      int n = off[a + 1] - off[a]; for (int32_t b : seen) { int m = off[b + 1] - off[b]; score[b] /= max(n, m); }   // длинная функция собирает больше общих четвёрок
      sort(seen.begin(), seen.end(), [&](int32_t x, int32_t y) { return prog[x] != prog[y] ? prog[x] < prog[y] : score[x] != score[y] ? score[x] > score[y] : x < y; });
      pat.set(&tok[off[a]], n); int p = -1, k = 0;
      for (int32_t b : seen) {
        if (prog[b] != p) { p = prog[b]; k = 0; } if (k >= K) continue; int m = off[b + 1] - off[b]; if (min(n, m) < minsim * max(n, m)) continue; k++; pairs++;
        float s = 1.f - (float)pat.dist(&tok[off[b]], m) / max(n, m); if (s >= minsim) R.push_back({(int32_t)a, b, s});
      }
      for (int32_t b : seen) score[b] = 0.f;
    }
  }
  FILE* f = fopen(out, "wb"); i64 E = 0; for (auto& R : res) { fwrite(R.data(), sizeof(Edge), R.size(), f); E += R.size(); } fclose(f); fprintf(stderr, "выровнено пар %lld, рёбер %lld\n", (long long)pairs, (long long)E); return 0;
}

static int align(const char* in, const char* out) {
  FILE* f = fopen(in, "rb"); fseek(f, 0, SEEK_END); i64 n = ftell(f) / 8; fseek(f, 0, SEEK_SET); vector<int32_t> ab(2 * n); rd(ab.data(), 4, 2 * n, f); fclose(f); vector<int32_t> r(4 * n, -1);
  #pragma omp parallel
  { vector<uint8_t> dir; vector<int> row;
    #pragma omp for schedule(dynamic, 16)
    for (i64 q = 0; q < n; q++) {
      int a = ab[2 * q], b = ab[2 * q + 1]; const u32 *x = &tok[off[a]], *y = &tok[off[b]]; i64 n1 = off[a + 1] - off[a], n2 = off[b + 1] - off[b]; if (n1 * n2 > 400000000ll) continue;
      // Общие начало и конец не выравниваются: это не меняет расстояния. Направление: 0 - совпало или замена, 1 - потеря слова a, 2 - вставка слова b.
      dir.assign((size_t)(n1 + 1) * (n2 + 1), 0); row.assign(n2 + 1, 0); for (i64 j = 0; j <= n2; j++) { row[j] = j; dir[j] = 2; }
      for (i64 i = 1; i <= n1; i++) { int diag = row[0]; row[0] = i; dir[i * (n2 + 1)] = 1; for (i64 j = 1; j <= n2; j++) { int d0 = diag + (x[i - 1] != y[j - 1]), d1 = row[j] + 1, d2 = row[j - 1] + 1; diag = row[j]; int d = min(d0, min(d1, d2)); row[j] = d; dir[i * (n2 + 1) + j] = d == d0 ? 0 : d == d1 ? 1 : 2; } }
      int M = 0, Sb = 0, I = 0, D = 0; i64 i = n1, j = n2; while (i || j) { uint8_t d = dir[i * (n2 + 1) + j]; if (i && j && d == 0) { if (x[i - 1] == y[j - 1]) M++; else Sb++; i--; j--; } else if (i && (d == 1 || !j)) { D++; i--; } else { I++; j--; } }
      r[4 * q] = M; r[4 * q + 1] = Sb; r[4 * q + 2] = I; r[4 * q + 3] = D;
    } }
  f = fopen(out, "wb"); fwrite(r.data(), 4, 4 * n, f); fclose(f); return 0;
}

int main(int c, char** v) {
  if (c >= 8 && !strcmp(v[1], "find")) { load(v[2]); return find(v[3], atoi(v[4]), atof(v[5]), atoi(v[6]), atoi(v[7])); }
  if (c >= 5 && !strcmp(v[1], "align")) { load(v[2]); return align(v[3], v[4]); }
  fprintf(stderr, "near find ВХОД РЁБРА K MINSIM DFMAX Q | near align ВХОД ПАРЫ ВЫХОД\n"); return 2;
}
