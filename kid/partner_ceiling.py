"""SOCIAL-3 — потолок по информации (по проверке кода до запуска, docs/2026-12-15_kid_partner.md, «Проверка кода»): лучшая возможная точность
на новых задачах (длины 1–7), если a видно целиком, а из b — только цифры маски проверки (eval_mask в kid/partner.py, те же повторы).
Байесовский ответ: скрытые цифры b независимы и равномерны, старшая — 1..9 (мерные наборы: kid2.batch с nd = T берёт b из [10^(T−1), 10^T));
ответ — самый частый среди дополнений скрытых цифр, засчитывается, если равен правде. Если дополнений не больше ENUM — перебор всех (точно),
иначе S случайных (оценка Монте-Карло; в среднем ниже точного потолка — ответ по выборке не всегда мода апостериорного; знак проверен самопроверкой, п. 3). Поток розыгрыша — [17, задача, длина, повтор].
Потолок не зависит от обучения и сида — считается один раз, в задании сводки.
python3 kid/partner_ceiling.py <out.json> [S]   |   --selftest"""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import partner as pa, kid2

VS = [0., .5, .75, .9, .95, 1.]; ENUM = 1000


def completions(bj, hid, S, rng, first_lo=1):
    """Дополнения скрытых цифр одного b (цифры от старшей). Перебор, если вариантов не больше ENUM, иначе S случайных. first_lo — наименьшая
    старшая цифра (1 — как в мерных наборах; 0 — мутант для самопроверки)."""
    T = len(bj); opts = [list(range(first_lo, 10)) if h == 0 else list(range(10)) for h in hid]; n = int(np.prod([len(o) for o in opts]))
    if n <= ENUM:
        grid = np.array(np.meshgrid(*opts, indexing="ij")).reshape(len(hid), -1).T
    else:
        grid = np.stack([rng.integers(o[0], 10, S) for o in opts], 1)
    d = np.tile(bj, (len(grid), 1)); d[:, hid] = grid
    return d @ (10 ** np.arange(T - 1, -1, -1, dtype=np.int64)), n <= ENUM


def ceil_set(a, b, ti, y, v, r, S, first_lo=1):
    """Верен ли байесовский ответ на каждом примере набора (0/1) и сколько примеров посчитано точно."""
    f = kid2.FAM[pa.FAMS[int(ti[0])]][1]; T, n = b.shape; pw = 10 ** np.arange(T - 1, -1, -1, dtype=np.int64)
    if v >= 1: return np.ones(n), n
    mask = pa.eval_mask(b, v, ti[0], r) if v > 0 else np.zeros(b.shape, bool)
    rng = np.random.default_rng([17, int(ti[0]), T, int(r)]); A = a.T @ pw; hits = np.zeros(n); exact = 0
    for j in range(n):
        hid = np.where(~mask[:, j])[0]
        if len(hid) == 0: hits[j] = 1; exact += 1; continue
        bs, ex = completions(b[:, j].copy(), hid, S, rng, first_lo); exact += ex
        vals, cnt = np.unique([f(int(A[j]), int(x)) for x in bs], return_counts=True); hits[j] = float(vals[cnt.argmax()] == y[j])
    return hits, exact


def ceiling(S=300, vs=VS, R=None):
    """{v: {"task": [8 — среднее по длинам 1–7], "len": [[8 × 7]], "exact": доля точно посчитанных}} — средние по повторам масок."""
    R = R or pa.R_EVAL; out = {}
    for v in vs:
        reps = R if 0 < v < 1 else 1; lens = []; ex = tot = 0
        for ins, oo in pa.tests_new():
            row = []
            for a, b, ti, y in ins:
                acc = 0.
                for r in range(reps): h, e = ceil_set(a, b, ti, y, v, r, S); acc += h.mean() / reps; ex += e; tot += len(y)
                row.append(round(acc, 6))
            lens.append(row)
        out[str(v)] = {"task": [round(float(np.mean(row)), 6) for row in lens], "len": lens, "exact": round(ex / tot, 4)}
    return out


def brute(A, bvis, f, first_lo=1):
    """Второй способ: все числа b нужной длины (старшая цифра ≥ first_lo), совпадающие с видимыми цифрами; ответ — самый частый."""
    T = len(bvis); lo = 10 ** (T - 1) if first_lo else 0; outs = []
    for B in range(lo, 10 ** T):
        s = str(B).zfill(T)
        if all(c is None or int(s[i]) == c for i, c in enumerate(bvis)): outs.append(f(A, B))
    vals, cnt = np.unique(outs, return_counts=True); return vals[cnt.argmax()], cnt.max() / len(outs)


def selftest():
    ok = True
    def chk(c, msg):
        nonlocal ok; ok &= bool(c); print(("OK  " if c else "ПРОВАЛ ") + msg)
    TN = pa.tests_new()
    # 1. полное зрение — потолок 1
    chk(all(ceil_set(a, b, ti, y, 1., 0, 50)[0].all() for ins, oo in TN for a, b, ti, y in ins[:3]), "v = 1: потолок 1 на всех задачах")
    # 2. перебор против второго способа (все числа b) на длинах 1–3, по всем задачам, v = ½, повторы 0–2
    bad = tot = 0; badm = 0
    for ins, oo in TN:
        f = kid2.FAM[pa.FAMS[int(ins[0][2][0])]][1]
        for a, b, ti, y in ins[:3]:
            T = b.shape[0]; pw = 10 ** np.arange(T - 1, -1, -1)
            for r in range(3):
                m = pa.eval_mask(b, .5, ti[0], r); h, e = ceil_set(a, b, ti, y, .5, r, 50); hm, _ = ceil_set(a, b, ti, y, .5, r, 50, first_lo=0)
                for j in range(len(y)):
                    want = brute(int(a[:, j] @ pw), [int(b[i, j]) if m[i, j] else None for i in range(T)], f)[0] == y[j]
                    bad += int(h[j] != want); badm += int(hm[j] != want); tot += 1
    chk(bad == 0 and badm > 0, f"перебор = второй способ (все числа b) на длинах 1–3, 8 задач, v = ½: расхождений {bad} из {tot}; мутант «старшая цифра может быть 0» — {badm}")
    # 3. Знак поправки Монте-Карло (по проверке кода до запуска, находка 8: прежняя проверка сравнивала смесь «перебор или МК(50)» с МК(400)
    # и знак не проверяла). Чистый перебор всех дополнений против S = 300 случайных (как в задании, где дополнений > 1000) на тех же наборах
    # и масках: длины 3–5, v = 0,4; 0,5; 0,75, повторы 0–1. По выводу (ответ перебора — мода апостериорного, он оптимален в среднем по b
    # из той же модели) МК в среднем ниже; ждём среднюю разность «МК − перебор» < 0 и по модулю < 0,02.
    global ENUM
    old = ENUM; diffs = []
    for v in (.4, .5, .75):
        for ins, oo in TN:
            for a, b, ti, y in ins[2:5]:
                for r in range(2):
                    ENUM = 10 ** 6; he, _ = ceil_set(a, b, ti, y, v, r, 300); ENUM = 0; hm, _ = ceil_set(a, b, ti, y, v, r, 300); diffs.append(hm.mean() - he.mean())
    ENUM = old; dm, se = float(np.mean(diffs)), float(np.std(diffs, ddof=1) / np.sqrt(len(diffs)))
    chk(dm + 2 * se < 0 and abs(dm) < .02, f"Монте-Карло (300) против чистого перебора, длины 3–5, v = 0,4–0,75: «МК − перебор» в среднем {dm:+.4f} (ст. ош. {se:.4f}) по {len(diffs)} наборам×маскам — ниже перебора на две ст. ош.")
    # 4. (a+b) mod 10, одна цифра, скрыта: старшая цифра 1..9 — потолок 1/9
    r = np.random.default_rng(3); a = r.integers(0, 10, (1, 900)); b = r.integers(1, 10, (1, 900)); ti = np.full(900, 8); y = (a[0] + b[0]) % 10
    h, e = ceil_set(a, b, ti, y, 0., 0, 50); chk(abs(h.mean() - 1 / 9) < .03 and e == 900, f"(a+b) mod 10, длина 1, b скрыто: потолок {h.mean():.3f} (ждём 1/9), всё перебором")
    print("ИТОГ:", "самопроверка прошла" if ok else "ЕСТЬ ПРОВАЛЫ"); return ok


if __name__ == "__main__":
    if "--selftest" in sys.argv: sys.exit(0 if selftest() else 1)
    out = sys.argv[1]; S = int(sys.argv[2]) if len(sys.argv) > 2 else 300
    res = ceiling(S); json.dump({"S": S, "ENUM": ENUM, "reps": pa.R_EVAL, "v": VS, "new": pa.NEW, "ceiling": res}, open(out, "w"), ensure_ascii=False)
    for v in VS: print(f"v = {v}: потолок по задачам " + " ".join(f"{x:.3f}" for x in res[str(v)]["task"]) + f" | среднее {np.mean(res[str(v)]['task']):.4f} | точно {res[str(v)]['exact']}")
