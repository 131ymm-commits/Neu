// ONION-06, этажи архива: свернуть отрезок ряда слов, где эталоны ищутся лишь внутри этого же отрезка (раньше по ходу).
// Прибор тот же, что в ONION-05: pieces.cpp (суффиксный массив, самый длинный повтор раньше, ссылка ценой в 3 слова).
#include "pieces.cpp"
#include <algorithm>

// cuts[0..m] - границы кусков, о которых докладываем; left[i*nm+j] - сколько слов осталось у куска i при повторах от mins[j] слов (вместе с ценой ссылок).
// upper >= 0 - слова уже плотно пронумерованы 0..upper; иначе нумерация делается здесь.
extern "C" int fold(const int32_t* t, i64 n, int32_t upper, const i64* cuts, int m, const int32_t* mins, int nm, i64* left) {
  memset(left, 0, 8LL * m * nm); if (n <= 0) return 0;
  vector<int32_t> own; const int32_t* s = t;
  if (upper < 0) { vector<int32_t> u(t, t + n); sort(u.begin(), u.end()); u.erase(unique(u.begin(), u.end()), u.end()); own.resize(n); for (i64 i = 0; i < n; i++) own[i] = (int32_t)(lower_bound(u.begin(), u.end(), t[i]) - u.begin()); s = own.data(); upper = (int32_t)u.size() - 1; }
  vector<int32_t> L(n), S(n);
  { vector<int32_t> sa(n), lcp(n); if (int e = build(s, n, upper, sa.data(), lcp.data())) return e; vector<int32_t> fr(n, 0); const int32_t one = 0; self(sa.data(), lcp.data(), n, fr.data(), &one, 1, mins[0], L.data(), S.data()); }
  const int32_t bin = mins[0]; i64 out[7];
  for (int i = 0; i < m; i++) for (int j = 0; j < nm; j++) { archive(s, L.data(), S.data(), nullptr, nullptr, cuts[i], cuts[i + 1], mins[j], &bin, 1, out); if (out[5]) return 2; left[(i64)i * nm + j] = out[0] + 3 * out[1]; }
  return 0;
}
