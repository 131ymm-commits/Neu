// ONION-05: архив без архива. Весь код программ - один ряд слов; суффиксный массив находит точные повторы любой длины (так сравнивают
// целые геномы: MUMmer). Повтор заменяется ссылкой на эталон. Вызывается из archive.py через ctypes; потоков внутри нет, вызовы независимы.
// Файл кончается своим разделителем, которого больше нигде нет, поэтому повтор не выходит за границу файла.
#include <algorithm>
#include <climits>
#include <cstdint>
#include <cstring>
#include <vector>
using namespace std;
typedef int64_t i64;

// Построение суффиксного массива SA-IS (изложение по AtCoder Library, CC0)
static vector<int> sais(const vector<int>& s, int upper) {
  int n = (int)s.size(); if (n == 0) return {}; if (n == 1) return {0}; if (n == 2) return s[0] < s[1] ? vector<int>{0, 1} : vector<int>{1, 0};
  vector<int> sa(n); vector<bool> ls(n); for (int i = n - 2; i >= 0; i--) ls[i] = s[i] == s[i + 1] ? ls[i + 1] : s[i] < s[i + 1];
  vector<int> sl(upper + 2), ss(upper + 2); for (int i = 0; i < n; i++) if (!ls[i]) ss[s[i]]++; else sl[s[i] + 1]++;
  for (int i = 0; i <= upper; i++) { ss[i] += sl[i]; if (i < upper) sl[i + 1] += ss[i]; }
  auto induce = [&](const vector<int>& lms) {
    fill(sa.begin(), sa.end(), -1); vector<int> buf(ss); for (int d : lms) if (d != n) sa[buf[s[d]]++] = d;
    buf = sl; sa[buf[s[n - 1]]++] = n - 1; for (int i = 0; i < n; i++) { int v = sa[i]; if (v >= 1 && !ls[v - 1]) sa[buf[s[v - 1]]++] = v - 1; }
    buf = sl; for (int i = n - 1; i >= 0; i--) { int v = sa[i]; if (v >= 1 && ls[v - 1]) sa[--buf[s[v - 1] + 1]] = v - 1; } };
  vector<int> map(n + 1, -1), lms; int m = 0; for (int i = 1; i < n; i++) if (!ls[i - 1] && ls[i]) { map[i] = m++; lms.push_back(i); }
  induce(lms); if (!m) return sa;
  vector<int> so; so.reserve(m); for (int v : sa) if (map[v] != -1) so.push_back(v);
  vector<int> rs(m); int ru = 0; rs[map[so[0]]] = 0;
  for (int i = 1; i < m; i++) { int l = so[i - 1], r = so[i], el = map[l] + 1 < m ? lms[map[l] + 1] : n, er = map[r] + 1 < m ? lms[map[r] + 1] : n; bool same = el - l == er - r; if (same) { while (l < el && s[l] == s[r]) l++, r++; if (l < el || l == n || r == n || s[l] != s[r]) same = false; } if (!same) ru++; rs[map[so[i]]] = ru; }
  vector<int> ra = sais(rs, ru); for (int i = 0; i < m; i++) so[i] = lms[ra[i]]; induce(so); return sa;
}

extern "C" {
// sa, lcp: порядок суффиксов и длина общего начала с предыдущим; слова 0..upper
int build(const int32_t* t, i64 n, int32_t upper, int32_t* sa, int32_t* lcp) {
  if (n >= INT_MAX) return 1; { vector<int> s(t, t + n); vector<int> a = sais(s, upper); memcpy(sa, a.data(), 4 * n); }
  vector<int32_t> phi(n); for (i64 r = 0; r < n; r++) phi[sa[r]] = r ? sa[r - 1] : -1;
  vector<int32_t>& pl = phi; i64 h = 0; for (i64 i = 0; i < n; i++) { i64 j = phi[i]; if (j < 0) { h = 0; pl[i] = 0; continue; } while (i + h < n && j + h < n && t[i + h] == t[j + h]) h++; pl[i] = (int32_t)h; if (h) h--; }
  for (i64 r = 0; r < n; r++) lcp[r] = pl[sa[r]]; return 0;
}

// Самый длинный повтор от каждого места среди РАЗРЕШЁННЫХ файлов ДРУГИХ программ. file[i] - файл места, prog[f] - программа файла, ok[f] - разрешён.
// L[i] - длина, src[i] - где лежит эталон (src может быть пустым указателем). Места с длиной меньше minl получают 0.
void other(const int32_t* sa, const int32_t* lcp, i64 n, const int32_t* fr, const int32_t* prog, const uint8_t* ok, int minl, int32_t* L, int32_t* src) {
  memset(L, 0, 4 * n); if (src) memset(src, 255, 4 * n);
  for (int dir = 0; dir < 2; dir++) { int p1 = -1, p2 = -1, m1 = 0, m2 = 0, s1 = -1, s2 = -1;
    for (i64 q = 0; q < n; q++) { i64 r = dir ? n - 1 - q : q; if (q) { int l = lcp[dir ? r + 1 : r]; if (l < m1) m1 = l; if (l < m2) m2 = l; }
      int f = fr[r], p = prog[f], b, s; if (p != p1) b = m1, s = s1; else b = m2, s = s2;
      if (b >= minl) { int i = sa[r]; if (b > L[i]) { L[i] = b; if (src) src[i] = s; } }
      if (ok[f]) { if (p != p1) { p2 = p1; m2 = m1; s2 = s1; p1 = p; } m1 = INT_MAX; s1 = sa[r]; } } }
}

// Самый длинный повтор от каждого места среди БОЛЕЕ РАННИХ мест ТОЙ ЖЕ программы (LPF; Crochemore и др.)
void self(const int32_t* sa, const int32_t* lcp, i64 n, const int32_t* fr, const int32_t* prog, int P, int minl, int32_t* L, int32_t* src) {
  struct E { int32_t pos, l, below; }; memset(L, 0, 4 * n); if (src) memset(src, 255, 4 * n); vector<vector<E>> st(P); vector<int> cur(P, 0);
  auto put = [&](const E& e, int l, int from) { if (l >= minl) { L[e.pos] = l; if (src) src[e.pos] = from; } };
  for (i64 r = 0; r <= n; r++) {
    if (r < n) for (int p = 0; p < P; p++) cur[p] = min(cur[p], lcp[r]);
    int lo = r < n ? prog[fr[r]] : 0, hi = r < n ? lo : P - 1;
    for (int p = lo; p <= hi; p++) { auto& S = st[p]; int i = r < n ? sa[r] : -1, l = r < n ? cur[p] : 0;
      while (!S.empty()) { E e = S.back(); if (i < e.pos) { if (e.l >= l) put(e, e.l, e.below); else put(e, l, i); l = min(l, e.l); } else if (l <= e.l) put(e, e.l, e.below); else break; S.pop_back(); }
      if (r < n) { S.push_back({(int32_t)i, l, S.empty() ? -1 : S.back().pos}); cur[p] = INT_MAX; } }
  }
}

// Сколько слов отрезка [a, b) лежит внутри повторов не короче minl
i64 cover(const int32_t* L, i64 a, i64 b, int minl) { i64 end = a, c = 0; for (i64 i = a; i < b; i++) { i64 e = L[i] >= minl ? min(b, i + L[i]) : 0; if (e > end) { c += e - max(end, i); end = e; } } return c; }

// Архив отрезка: идём слева направо, берём самый длинный повтор (свой раньше или чужой), иначе слово остаётся. Ссылка стоит link слов.
// out: 0 слов осталось, 1 ссылок на своё, 2 ссылок на чужое, 3 слов за ссылками на своё, 4 слов за ссылками на чужое, 5 неверных ссылок;
// 6.. слов, снятых ссылками, по длине куска: 6+k для длины из [bins[k], bins[k+1])
void archive(const int32_t* t, const int32_t* Ls, const int32_t* Ss, const int32_t* Lo, const int32_t* So, i64 a, i64 b, int minl, const int32_t* bins, int nb, i64* out) {
  memset(out, 0, 8 * (6 + nb));
  for (i64 i = a; i < b;) { int s = Ls ? Ls[i] : 0, o = Lo ? Lo[i] : 0, l = max(s, o); if (l > b - i) l = (int)(b - i); if (l < minl) { out[0]++; i++; continue; }
    bool mine = s >= o; i64 from = mine ? (Ss ? Ss[i] : -1) : (So ? So[i] : -1); if (from >= 0 && memcmp(t + from, t + i, 4ull * l)) out[5]++; if (mine && from >= i) out[5]++;
    out[mine ? 1 : 2]++; out[mine ? 3 : 4] += l; int k = nb - 1; while (k > 0 && l < bins[k]) k--; out[6 + k] += l; i += l; }
}
}
