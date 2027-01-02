"""Луковичный малыш (слова автора 12.12.2026: «Для тензорной луковицы выбираю вариант В — комбинированная модель…
Подумай и о такой архитектуре. Может она будет быстрее эвалюционировать»).
Скрытый слой — слои луковицы: ядро (core нейронов) и по оболочке на каждый новый урок (block нейронов).
- Вертикальные связи: нейрон оболочки b читает состояния ядра и всех оболочек ≤ b (блочно-нижнетреугольная маска Wh).
  Внутренние слои внешние не читают — «построение сложного из простого».
- Горизонтальные связи: внутри оболочки — полная матрица.
- Заморозка: учится только текущая оболочка; внутренние слои после урока закреплены (основания не размываются).
  Выход Wo учится весь — он «верхний слой», где диагональные связи сходятся.
- Обратная трассировка «от теоремы к основаниям» — тест удаления (kid/kidmap.py) по оболочкам.
Интерфейс — как RNN из kid2."""
import numpy as np
import kid2


class Onion(kid2.RNN):
    def __init__(s, rng, core=64, block=12, n_stages=None):
        n = n_stages or kid2.F; kid2.H = core + block * (n - 1); super().__init__(rng)
        s.core, s.block = core, block; s.layer = np.zeros(kid2.H, int)
        for b in range(1, n): s.layer[core + block * (b - 1): core + block * b] = b
        s.M = (s.layer[:, None] <= s.layer[None, :]).astype(np.float32)  # Wh[i,j]: из i в j, если слой i ≤ слой j
        s.cur = 0; s.p["Wh"] *= s.M; s._fix()
    def _fix(s):
        act = s.layer <= s.cur; tr = s.layer == s.cur
        if not hasattr(s, "snap"): s.snap = {k: s.p[k].copy() for k in ("Wx", "Wh", "bh")}
        for k in ("Wx", "Wh"): s.p[k][:, ~tr] = s.snap[k][:, ~tr]
        s.p["bh"][~tr] = s.snap["bh"][~tr]
        s.p["Wx"][:, ~act] = 0; s.p["Wh"][:, ~act] = 0; s.p["bh"][~act] = 0; s.p["Wh"][~act, :] = 0; s.p["Wo"][~act, :] = 0
        s.p["Wh"] *= s.M
    def step(s, X, Y, w, lr, ewc=0.):
        P = super().step(X, Y, w, lr, 0.); s._fix(); return P   # заморозка вместо EWC
    def grow(s):  # урок пройден: оболочка закреплена, открывается следующая
        if s.cur < s.layer.max():
            s.snap = {k: s.p[k].copy() for k in ("Wx", "Wh", "bh")}; s.cur += 1
            new = s.layer == s.cur; r = np.random.default_rng(s.cur)
            s.p["Wx"][:, new] = r.normal(0, kid2.IN ** -.5, (kid2.IN, new.sum())); s.p["Wh"][:, new] = r.normal(0, .5 * kid2.H ** -.5, (kid2.H, new.sum()))
            s.p["Wh"] *= s.M; s.snap = {k: s.p[k].copy() for k in ("Wx", "Wh", "bh")}
            for k in ("Wx", "Wh"): s.snap[k][:, new] = 0
            s.snap["bh"][new] = 0; s.snap_new = new
            s._fix_new()
    def _fix_new(s):  # снимок не держит новую оболочку: она учится
        act = s.layer <= s.cur; tr = s.layer == s.cur
        for k in ("Wx", "Wh"): s.snap[k][:, tr] = s.p[k][:, tr]
        s.snap["bh"][tr] = s.p["bh"][tr]
