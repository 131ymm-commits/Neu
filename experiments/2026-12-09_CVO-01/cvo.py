#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CVO-01 «СОВЕТ-ПРОТИВ-ОДНОЙ», редакция 2 (HYPOTHESIS.md): совет голов Claude против одной головы при равной цене
на задачах мира EVO (генератор CLAUDE-01, тип I, с уровнями труднее).

Задача: скрытая целочисленная функция f по шаблону (TEMPL). Голова видит описание шаблона, учебные примеры (x, f(x)) из
окна [-60, 60] и точки запроса (внутри окна и |x| от 1000 до 10000). Ответ головы — значения f в точках запроса (главная мера),
формула (только диагностика) и уверенность. Правду считает код. Из ответов голов ничего не исполняется: формула головы
разбирается белым списком грамматики (DSL ниже) в своё дерево и считается своим интерпретатором; eval/exec нет.

Однозначность: код перебирает все функции того же шаблона, согласные с учебными примерами, и требует, чтобы они совпадали
на всех точках проверки (окно -100..100, 500 далёких точек и точки запроса); иначе добавляет пример в окне, где они расходятся,
или отбрасывает функцию (счёт отброшенных — в gen).

Команды:
  python3 cvo.py gen   --templates T3,T5 --seeds 900000:900004 --out ITEMS.json
  python3 cvo.py run   --items ITEMS.json --arms S1,SK,C,A --k 8 --cap-usd 1.5 --out ANSWERS.json [--stub] [--workers 4]
  python3 cvo.py score --items ITEMS.json --answers ANSWERS.json --out SCORE.json
"""
import argparse
import hashlib
import json
import os
import random
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np

MODEL_DEFAULT = 'claude-haiku-5-5'
# Цены за миллион токенов (вход, выход) — справочник API от 09.12.2026 (навык claude-api, shared/models.md); у Haiku 5.5 — для
# подсказки до 100 тыс. токенов (выше — 0,50 / 2,50). Кэш не используется.
PRICES = {'claude-haiku-5-5': (0.10, 0.50), 'claude-sonnet-5-5': (2.0, 10.0), 'claude-opus-5-5': (4.0, 20.0)}
PRICES_LONG = {'claude-haiku-5-5': (0.50, 2.50)}

# ------------------------------------------------------------------------------------------------ примитивы (как CLAUDE-01)
KINDS = ('lin', 'mod', 'div', 'dsum', 'rev', 'sqm', 'abs', 'xor')


def prim_list():
    out = [('lin', a, b) for a in (-3, -2, 2, 3, 5) for b in range(-9, 10)]
    out += [('mod', m) for m in (5, 6, 7, 9, 11)]
    out += [('div', k) for k in (2, 3, 4, 5)]
    out += [('dsum',), ('rev',)]
    out += [('sqm', p) for p in (13, 17, 19, 23)]
    out += [('abs', c) for c in range(-20, 21)]
    out += [('xor', k) for k in (3, 5, 6, 9, 12)]
    return out


PRIMS = prim_list()
NP_ = len(PRIMS)          # 156
W_LO, W_HI = -60, 60      # учебное окно
C_RANGE = list(range(-30, 31))


def dsum(x):
    return sum(map(int, str(abs(x))))


def rev(x):
    s = str(abs(x))[::-1].lstrip('0') or '0'
    return int(s) * (1 if x >= 0 else -1)


def ap(p, x):
    """Примитив на целом Python (путь 1 правды: строки для цифр)."""
    k = p[0]
    if k == 'lin':
        return p[1] * x + p[2]
    if k == 'mod':
        return x % p[1]
    if k == 'div':
        return x // p[1]
    if k == 'dsum':
        return dsum(x)
    if k == 'rev':
        return rev(x)
    if k == 'sqm':
        return (x * x) % p[1]
    if k == 'abs':
        return abs(x - p[1])
    if k == 'xor':
        return x ^ p[1]
    raise ValueError(p)


def ap_np(p, X):
    """Примитив на массиве int64 (путь 2 правды: цифры арифметикой). Остаток и деление numpy — как в Python."""
    k = p[0]
    if k == 'lin':
        return p[1] * X + p[2]
    if k == 'mod':
        return np.mod(X, p[1])
    if k == 'div':
        return np.floor_divide(X, p[1])
    if k == 'dsum':
        a = np.abs(X)
        s = np.zeros_like(a)
        while (a > 0).any():
            s += a % 10
            a = a // 10
        return s
    if k == 'rev':
        a = np.abs(X)
        r = np.zeros_like(a)
        while (a > 0).any():
            m = a > 0
            r[m] = r[m] * 10 + a[m] % 10
            a = a // 10
        return np.where(X < 0, -r, r)
    if k == 'sqm':
        return np.mod(X * X, p[1])
    if k == 'abs':
        return np.abs(X - p[1])
    if k == 'xor':
        return np.bitwise_xor(X, p[1])
    raise ValueError(p)


def rand_prim(r):
    kind = r.choice(KINDS)
    return r.choice([p for p in PRIMS if p[0] == kind])


def pf(p, e='x'):
    """Примитив p от выражения e — строкой формулы (синтаксис DSL)."""
    k = p[0]
    a = e if re.fullmatch(r'x|-?\d+', e) else f'({e})'
    if k == 'lin':
        return f'{p[1]}*{a} {"+" if p[2] >= 0 else "-"} {abs(p[2])}'
    if k == 'mod':
        return f'{a} % {p[1]}'
    if k == 'div':
        return f'{a} // {p[1]}'
    if k == 'dsum':
        return f'dsum({e})'
    if k == 'rev':
        return f'rev({e})'
    if k == 'sqm':
        return f'({a}*{a}) % {p[1]}'
    if k == 'abs':
        return f'abs({e} {"-" if p[1] >= 0 else "+"} {abs(p[1])})'
    if k == 'xor':
        return f'{a} ^ {p[1]}'
    raise ValueError(p)


# ------------------------------------------------------------------------------------------------ шаблоны
TEMPL = {
    'T2': dict(text='f(x) = A(x), если x % m == t; иначе f(x) = B(x)', slots='AB', comp=(), thr=False, ms=(2, 3, 4)),
    'T3': dict(text='f(x) = A(x), если x < c; иначе f(x) = B(x), если x % m == t; иначе f(x) = C(x)', slots='ABC', comp=(),
               thr=True, ms=(2, 3)),
    'T4': dict(text='f(x) = A(B(x)) — примитив A применён к значению примитива B', slots='AB', comp=('AB',), thr=False, ms=()),
    'T5': dict(text='f(x) = A(B(x)), если x < c; иначе f(x) = C(x)', slots='ABC', comp=('AB',), thr=True, ms=()),
    'T6': dict(text='f(x) = A(B(x)), если x % m == t; иначе f(x) = C(D(x))', slots='ABCD', comp=('AB', 'CD'), thr=False,
               ms=(2, 3)),
}


def rand_fn(T, r):
    meta = TEMPL[T]
    fn = dict(T=T, s={k: rand_prim(r) for k in meta['slots']})
    if meta['thr']:
        fn['c'] = r.choice(C_RANGE)
    if meta['ms']:
        fn['m'] = r.choice(meta['ms'])
        fn['t'] = r.randrange(fn['m'])
    return fn


def f_scalar(fn, x):
    T, s = fn['T'], fn['s']
    if T == 'T2':
        return ap(s['A'], x) if x % fn['m'] == fn['t'] else ap(s['B'], x)
    if T == 'T3':
        return ap(s['A'], x) if x < fn['c'] else (ap(s['B'], x) if x % fn['m'] == fn['t'] else ap(s['C'], x))
    if T == 'T4':
        return ap(s['A'], ap(s['B'], x))
    if T == 'T5':
        return ap(s['A'], ap(s['B'], x)) if x < fn['c'] else ap(s['C'], x)
    if T == 'T6':
        return ap(s['A'], ap(s['B'], x)) if x % fn['m'] == fn['t'] else ap(s['C'], ap(s['D'], x))
    raise ValueError(T)


def f_np(fn, X):
    T, s = fn['T'], fn['s']
    if T == 'T2':
        return np.where(np.mod(X, fn['m']) == fn['t'], ap_np(s['A'], X), ap_np(s['B'], X))
    if T == 'T3':
        return np.where(X < fn['c'], ap_np(s['A'], X),
                        np.where(np.mod(X, fn['m']) == fn['t'], ap_np(s['B'], X), ap_np(s['C'], X)))
    if T == 'T4':
        return ap_np(s['A'], ap_np(s['B'], X))
    if T == 'T5':
        return np.where(X < fn['c'], ap_np(s['A'], ap_np(s['B'], X)), ap_np(s['C'], X))
    if T == 'T6':
        return np.where(np.mod(X, fn['m']) == fn['t'], ap_np(s['A'], ap_np(s['B'], X)), ap_np(s['C'], ap_np(s['D'], X)))
    raise ValueError(T)


def formula(fn):
    T, s = fn['T'], fn['s']
    if T == 'T2':
        return f"({pf(s['A'])}) if x % {fn['m']} == {fn['t']} else ({pf(s['B'])})"
    if T == 'T3':
        return (f"({pf(s['A'])}) if x < {fn['c']} else (({pf(s['B'])}) if x % {fn['m']} == {fn['t']} "
                f"else ({pf(s['C'])}))")
    if T == 'T4':
        return pf(s['A'], pf(s['B']))
    if T == 'T5':
        return f"({pf(s['A'], pf(s['B']))}) if x < {fn['c']} else ({pf(s['C'])})"
    if T == 'T6':
        return f"({pf(s['A'], pf(s['B']))}) if x % {fn['m']} == {fn['t']} else ({pf(s['C'], pf(s['D']))})"
    raise ValueError(T)


# ------------------------------------------------------------------------------------------------ однозначность
def structures(T):
    meta = TEMPL[T]
    cs = C_RANGE if meta['thr'] else [None]
    mts = [(m, t) for m in meta['ms'] for t in range(m)] if meta['ms'] else [(None, None)]
    return [(c, m, t) for c in cs for (m, t) in mts]


def regions(T, X, c, m, t):
    """Области шаблона при структуре (c, m, t): список (маска, вид кандидатов: 'P' — примитив, 'C' — композиция)."""
    if T == 'T2':
        k = np.mod(X, m) == t
        return [(k, 'P'), (~k, 'P')]
    if T == 'T3':
        lo = X < c
        k = np.mod(X, m) == t
        return [(lo, 'P'), (~lo & k, 'P'), (~lo & ~k, 'P')]
    if T == 'T4':
        return [(np.ones(len(X), bool), 'C')]
    if T == 'T5':
        lo = X < c
        return [(lo, 'C'), (~lo, 'P')]
    if T == 'T6':
        k = np.mod(X, m) == t
        return [(k, 'C'), (~k, 'C')]
    raise ValueError(T)


def prim_matrix(X):
    return np.stack([ap_np(p, X) for p in PRIMS])


def comp_matrix(PVX):
    """Строка a*NP_ + b — композиция PRIMS[a](PRIMS[b](x))."""
    return np.concatenate([ap_np(PRIMS[a], PVX) for a in range(NP_)], axis=0)


def cand_values(kind, cand, PVv, mv):
    if kind == 'P':
        return PVv[cand][:, mv]
    out = np.empty((len(cand), int(mv.sum())), np.int64)
    a_idx, b_idx = np.divmod(cand, NP_)
    inner = PVv[:, mv]
    for a in np.unique(a_idx):
        sel = np.nonzero(a_idx == a)[0]
        out[sel] = ap_np(PRIMS[int(a)], inner[b_idx[sel]])
    return out


def region_disagreement(kind, cand, PVv, mv, chunk=512):
    """Значения первого кандидата на точках mv и маска точек, где хоть один кандидат с ним расходится.
    Считается кусками; после первого куска с расхождением — выход (для добавления примера хватает одной точки расхождения;
    полная проверка нужна только там, где расхождений нет, а там кандидатов мало)."""
    first = cand_values(kind, cand[:1], PVv, mv)[0]
    dis = np.zeros(int(mv.sum()), bool)
    for i in range(1, len(cand), chunk):
        V = cand_values(kind, cand[i:i + chunk], PVv, mv)
        dis |= (V != first).any(axis=0)
        if dis.any():
            break
    return first, dis


def ambiguity(T, X_ex, y_ex, X_ev):
    """Все функции шаблона T, согласные с примерами (X_ex, y_ex). Возвращает (число согласных структур, маска точек X_ev,
    где значения согласных функций расходятся; маска может быть неполной, но пуста только при полной однозначности)."""
    PVe, PVv = prim_matrix(X_ex), prim_matrix(X_ev)
    CVe = comp_matrix(PVe) if TEMPL[T]['comp'] else None
    bad = np.zeros(len(X_ev), bool)
    ref, n_ok = None, 0
    for (c, m, t) in structures(T):
        regs_e, regs_v = regions(T, X_ex, c, m, t), regions(T, X_ev, c, m, t)
        cands = []
        for me, kind in regs_e:
            M = PVe if kind == 'P' else CVe
            cand = np.nonzero((M[:, me] == y_ex[me]).all(axis=1))[0] if me.any() else np.arange(M.shape[0])
            if len(cand) == 0:
                break
            cands.append(cand)
        if len(cands) < len(regs_e):
            continue
        n_ok += 1
        pred = np.zeros(len(X_ev), np.int64)
        for cand, (me, kind), (mv, _) in zip(cands, regs_e, regs_v):
            if not mv.any():
                continue
            first, dis = region_disagreement(kind, cand, PVv, mv)
            bad[np.nonzero(mv)[0][dis]] = True
            pred[mv] = first
        if ref is None:
            ref = pred
        else:
            bad |= pred != ref
    return n_ok, bad


def degenerate(fn, X):
    """Причина отбросить функцию до примеров (только по правде): мало разных значений в окне, совпавшие ветви,
    композиция, равная одному примитиву."""
    T, s = fn['T'], fn['s']
    win = (X >= W_LO) & (X <= W_HI)
    if len(np.unique(f_np(fn, X)[win])) < 6:
        return 'мало разных значений в окне'
    branches = []
    if T in ('T2', 'T3'):
        branches = [ap_np(s[k], X) for k in TEMPL[T]['slots']]
    else:
        comps = [ap_np(s[a], ap_np(s[b], X)) for a, b in TEMPL[T]['comp']]
        PV = prim_matrix(X)
        for v in comps:
            if (PV == v).all(axis=1).any():
                return 'композиция равна одному примитиву'
        branches = comps + ([ap_np(s['C'], X)] if T == 'T5' else [])
    for i in range(len(branches)):
        for j in range(i + 1, len(branches)):
            if (branches[i] == branches[j]).all():
                return 'ветви совпадают'
    return None


def make_item(T, seed, n0=20, n_in=3, n_far=5, n_grid_far=500, max_ex=40, tries=60):
    r = random.Random(f'CVO01|{T}|{seed}')
    rejects = {}
    for attempt in range(1, tries + 1):
        fn = rand_fn(T, r)
        far = set()
        while len(far) < n_far:
            far.add(r.choice((-1, 1)) * r.randint(1000, 10000))
        far = sorted(far)
        grid_far = {r.choice((-1, 1)) * r.randint(101, 10000) for _ in range(n_grid_far)}
        X_ev = np.array(sorted(set(range(-100, 101)) | grid_far | set(far)), np.int64)
        why = degenerate(fn, X_ev)
        if why:
            rejects[why] = rejects.get(why, 0) + 1
            continue
        ex = r.sample(range(W_LO, W_HI + 1), n0)
        while True:
            X_ex = np.array(sorted(ex), np.int64)
            y_ex = f_np(fn, X_ex)
            n_ok, bad = ambiguity(T, X_ex, y_ex, X_ev)
            if not bad.any():
                break
            exs = set(ex)
            cand = [int(x) for x in X_ev[bad] if W_LO <= x <= W_HI and int(x) not in exs]
            if not cand or len(ex) >= max_ex:
                ex = None
                break
            ex.append(r.choice(cand))
        if ex is None:
            rejects['неоднозначна'] = rejects.get('неоднозначна', 0) + 1
            continue
        exs = set(ex)
        unseen = [x for x in range(W_LO, W_HI + 1) if x not in exs]
        q_in = []
        if 'c' in fn:
            near = [x for x in unseen if abs(x - fn['c']) <= 3]
            if near:
                q_in.append(r.choice(near))
        while len(q_in) < n_in:
            x = r.choice(unseen)
            if x not in q_in:
                q_in.append(x)
        q = q_in + far
        r.shuffle(q)
        grid = [int(x) for x in X_ev]
        fnj = json.loads(json.dumps(fn))
        return dict(
            id=f'{T}-{seed}', T=T, seed=seed,
            public=dict(examples=[[int(x), f_scalar(fn, int(x))] for x in sorted(ex)], queries=[int(x) for x in q]),
            secret=dict(fn=fnj, formula=formula(fn), truth=[f_scalar(fn, x) for x in q],
                        far=[bool(abs(x) > W_HI) for x in q], grid=grid, grid_y=[f_scalar(fn, x) for x in grid]),
            gen=dict(attempts=attempt, rejects=rejects, n_examples=len(ex), n_struct_ok=int(n_ok)))
    raise RuntimeError(f'{T}-{seed}: нет однозначной функции за {tries} попыток: {rejects}')


# ------------------------------------------------------------------------------------------------ DSL (формула головы)
class DSLError(ValueError):
    pass


_TOK = re.compile(r'\s*(?:(\d+)|(//|<=|>=|==|!=|[-+*%^()<>])|([A-Za-z_]+))')
_FUNCS = ('abs', 'dsum', 'rev')
_NAMES = set(_FUNCS) | {'x', 'if', 'else'}
MAX_ABS = 10 ** 15


def tokenize(s):
    s = (s or '').replace('−', '-').replace('×', '*').replace('–', '-').strip()
    if not s or len(s) > 500:
        raise DSLError('пустая или длиннее 500 знаков')
    out, pos = [], 0
    while pos < len(s):
        m = _TOK.match(s, pos)
        if not m or m.end() == pos:
            raise DSLError(f'непонятный знак в позиции {pos}')
        num, op, name = m.groups()
        if num is not None:
            if len(num) > 15:
                raise DSLError('слишком длинное число')
            out.append(('num', int(num)))
        elif op is not None:
            out.append(('op', op))
        elif name is not None:
            if name not in _NAMES:
                raise DSLError(f'имя вне грамматики: {name}')
            out.append(('name', name))
        pos = m.end()
        if pos < len(s) and s[pos:].strip() == '':
            break
    return out


class _Parser:
    def __init__(self, toks):
        self.t, self.i, self.n = toks, 0, 0

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else (None, None)

    def take(self, tok=None):
        cur = self.peek()
        if tok is not None and cur != tok:
            raise DSLError(f'ждал {tok[1]}, встретил {cur[1]}')
        if cur == (None, None):
            raise DSLError('формула оборвалась')
        self.i += 1
        self.n += 1
        if self.n > 200:
            raise DSLError('слишком большая формула')
        return cur

    def expr(self):
        body = self.xor()
        if self.peek() == ('name', 'if'):
            self.take()
            cond = self.cmp()
            self.take(('name', 'else'))
            return ('if', cond, body, self.expr())
        return body

    def cmp(self):
        left = self.xor()
        op = self.peek()
        if op[0] == 'op' and op[1] in ('<', '<=', '>', '>=', '==', '!='):
            self.take()
            return ('cmp', op[1], left, self.xor())
        raise DSLError('в условии нужно сравнение')

    def xor(self):
        n = self.arith()
        while self.peek() == ('op', '^'):
            self.take()
            n = ('bin', '^', n, self.arith())
        return n

    def arith(self):
        n = self.term()
        while self.peek() in (('op', '+'), ('op', '-')):
            op = self.take()[1]
            n = ('bin', op, n, self.term())
        return n

    def term(self):
        n = self.unary()
        while self.peek() in (('op', '*'), ('op', '//'), ('op', '%')):
            op = self.take()[1]
            n = ('bin', op, n, self.unary())
        return n

    def unary(self):
        if self.peek() in (('op', '-'), ('op', '+')):
            op = self.take()[1]
            return ('neg', self.unary()) if op == '-' else self.unary()
        return self.atom()

    def atom(self):
        k, v = self.peek()
        if k == 'num':
            self.take()
            return ('num', v)
        if (k, v) == ('name', 'x'):
            self.take()
            return ('x',)
        if k == 'name' and v in _FUNCS:
            self.take()
            self.take(('op', '('))
            e = self.expr()
            self.take(('op', ')'))
            return ('fn', v, e)
        if (k, v) == ('op', '('):
            self.take()
            e = self.expr()
            self.take(('op', ')'))
            return e
        raise DSLError(f'неожиданный знак: {v}')


def parse(s):
    p = _Parser(tokenize(s))
    tree = p.expr()
    if p.i != len(p.t):
        raise DSLError('лишнее после конца формулы')
    return tree


def _chk(v):
    if abs(v) > MAX_ABS:
        raise DSLError('значение вне предела')
    return v


def ev(tree, x):
    k = tree[0]
    if k == 'num':
        return tree[1]
    if k == 'x':
        return x
    if k == 'neg':
        return _chk(-ev(tree[1], x))
    if k == 'fn':
        a = ev(tree[2], x)
        return {'abs': abs, 'dsum': dsum, 'rev': rev}[tree[1]](a)
    if k == 'bin':
        a, b = ev(tree[2], x), ev(tree[3], x)
        op = tree[1]
        if op in ('//', '%') and b == 0:
            raise DSLError('деление на ноль')
        return _chk({'+': lambda: a + b, '-': lambda: a - b, '*': lambda: a * b, '//': lambda: a // b,
                     '%': lambda: a % b, '^': lambda: a ^ b}[op]())
    if k == 'if':
        c = tree[1]
        a, b = ev(c[2], x), ev(c[3], x)
        ok = {'<': a < b, '<=': a <= b, '>': a > b, '>=': a >= b, '==': a == b, '!=': a != b}[c[1]]
        return ev(tree[2], x) if ok else ev(tree[3], x)
    raise DSLError(f'узел {k}')


def formula_values(s, xs):
    """Значения формулы головы в точках xs своим интерпретатором; None, если формула не разбирается или падает."""
    try:
        tree = parse(s)
        return [ev(tree, int(x)) for x in xs]
    except (DSLError, RecursionError):
        return None


# ------------------------------------------------------------------------------------------------ подсказки
PRIM_TEXT = """  • a*x + b — a ∈ {−3, −2, 2, 3, 5}, b — целое от −9 до 9;
  • x % m — остаток как в Python: всегда от 0 до m−1, в том числе для отрицательных x (−7 % 5 = 3); m ∈ {5, 6, 7, 9, 11};
  • x // k — деление с округлением вниз, как в Python (−7 // 2 = −4); k ∈ {2, 3, 4, 5};
  • dsum(x) — сумма цифр числа |x| (dsum(−305) = 8);
  • rev(x) — цифры |x| в обратном порядке без ведущих нулей, знак x сохраняется (rev(−120) = −21);
  • (x*x) % p — p ∈ {13, 17, 19, 23};
  • abs(x − c) — c — целое от −20 до 20;
  • x ^ k — побитовое исключающее «или», как в Python; для отрицательных x — в дополнительном коде (−5 ^ 3 = −8); k ∈ {3, 5, 6, 9, 12}."""

STRUCT_TEXT = {'T2': 'Здесь m ∈ {2, 3, 4}, t — целое от 0 до m−1.', 'T3': 'Здесь c — целое от −30 до 30, m ∈ {2, 3}, t — целое от 0 до m−1.',
               'T4': '', 'T5': 'Здесь c — целое от −30 до 30.', 'T6': 'Здесь m ∈ {2, 3}, t — целое от 0 до m−1.'}

FORMAT_TEXT = """Ответ — объект JSON с полями:
  formula — f выражением от x в синтаксисе Python: целые числа, x, + - * // % ^, abs(...), dsum(...), rev(...), скобки и условие вида «A if x < c else B» или «A if x % m == t else B». Пример: (3*x + 5) if x < -4 else (dsum(x) if x % 3 == 1 else (x*x) % 17);
  values — список из {n} целых чисел: значения f в точках запроса, в том же порядке;
  confidence — твоя вероятность (от 0 до 1), что ВСЕ значения в values верны;
  note — коротко, до 80 слов: как найдена f и что проверено.
Инструментов нет: считай в уме и проверяй себя."""


def task_text(item):
    T = item['T']
    pub = item['public']
    slots = ', '.join(TEMPL[T]['slots'])
    ex = '\n'.join(f'  x = {x} → f(x) = {y}' for x, y in pub['examples'])
    qs = '\n'.join(f'  {i + 1}) x = {x}' for i, x in enumerate(pub['queries']))
    st = STRUCT_TEXT[T]
    return (f'Скрытая функция f сопоставляет каждому целому x целое f(x). Она собрана по шаблону\n\n    {TEMPL[T]["text"]}\n\n'
            f'где {slots} — примитивы из этого списка (параметры — целые):\n{PRIM_TEXT}\n{st}\n'
            f'Учебные примеры однозначно задают значения f во всех точках запроса.\n\n'
            f'Учебные примеры ({len(pub["examples"])} штук):\n{ex}\n\n'
            f'Точки запроса ({len(pub["queries"])} штук):\n{qs}\n\n'
            f'Найди f и дай её значения во всех точках запроса.')


SYS_S1 = 'Ты решаешь задачу на поиск скрытой функции по примерам.'
LENSES = ('(1) формалист — выпиши гипотезу точно и сверь её с каждым учебным примером, не пропуская ни одного; '
          '(2) интуит — ищи целостный образ: периодичность, симметрию, скачки, рост; смело выдвигай гипотезы; '
          '(3) скептик — ищи, чем гипотеза может обмануть: противоречащие примеры, другие функции шаблона, согласные с теми же '
          'примерами, ловушки остатков, деления и «исключающего или» для отрицательных x; '
          '(4) инженер — точно посчитай значения в точках запроса (для «исключающего или» — через двоичную запись, для больших x — '
          'по шагам) и перепроверь арифметику.')
SYS_S4 = f'Ты решаешь задачу на поиск скрытой функции по примерам. Пройди задачу по очереди глазами четырёх специалистов: {LENSES} Затем дай ответ.'

# Роли — по образу council.js (формалист, интуит, скептик, инженер); специализация переписана под задачу (DESIGN.md, §3).
HEADS = {
    'Левое (формалист)': 'Ты — левое полушарие совета, формалист. Ты мыслишь определениями и проверками: выписываешь гипотезу точно и сверяешь её с каждым учебным примером, не пропуская ни одного. Требуешь точных формулировок.',
    'Правое (интуит)': 'Ты — правое полушарие совета, интуит. Ты мыслишь целостными образами и аналогиями: замечаешь периодичность, симметрию, скачки и рост в рядах значений и смело выдвигаешь гипотезы, которые упустили остальные.',
    'Скептик': 'Ты — скептик совета. Твоя работа — найти, как гипотеза может обмануть совет: примеры, которые ей противоречат; другие функции шаблона, согласные с теми же примерами; ловушки остатков, деления и «исключающего или» для отрицательных x.',
    'Инженер': 'Ты — инженер совета. Ты отвечаешь за точный счёт: аккуратно вычисляешь значения в точках запроса (для «исключающего или» — через двоичную запись, для больших x — по шагам) и перепроверяешь арифметику других.',
}
# Дословно из council.js.
CALLOSUM = 'Ты — мозолистое тело совета: координатор между полушариями и специалистами. Ты не предлагаешь своё, а передаёшь, сталкиваешь и сводишь: находишь согласия, реальные разногласия и вопросы, на которые головы должны ответить друг другу.'
SYS_APPLY = 'Ты точно вычисляешь значения заданной функции.'

ANS = {'type': 'object', 'properties': {'formula': {'type': 'string'}, 'values': {'type': 'array', 'items': {'type': 'integer'}},
                                        'confidence': {'type': 'number'}, 'note': {'type': 'string'}},
       'required': ['formula', 'values', 'confidence', 'note'], 'additionalProperties': False}
VALS = {'type': 'object', 'properties': {'values': {'type': 'array', 'items': {'type': 'integer'}}, 'confidence': {'type': 'number'},
                                         'note': {'type': 'string'}},
        'required': ['values', 'confidence', 'note'], 'additionalProperties': False}
TEXT = {'type': 'object', 'properties': {'text': {'type': 'string'}}, 'required': ['text'], 'additionalProperties': False}
VOTE = {'type': 'object', 'properties': {'vote': {'type': 'string', 'enum': ['за', 'против', 'воздерживаюсь']}, 'reason': {'type': 'string'},
                                         'required_change': {'type': 'string'}},
        'required': ['vote', 'reason', 'required_change'], 'additionalProperties': False}


def fmt(item):
    return FORMAT_TEXT.replace('{n}', str(len(item['public']['queries'])))


def show_answer(name, rec):
    d = rec.get('data') if rec and rec.get('ok') else None
    if not d:
        return f'### {name}\n(ответа нет: {rec.get("error") if rec else "нет вызова"})'
    return (f'### {name}\nформула: {d.get("formula", "")}\nзначения: {d.get("values")}\nуверенность: {d.get("confidence")}\n'
            f'пояснение: {d.get("note", "")}')


def apply_text(item):
    qs = '\n'.join(f'  {i + 1}) x = {x}' for i, x in enumerate(item['public']['queries']))
    return (f'Функция f задана формулой (синтаксис Python):\n\n    f(x) = {item["secret"]["formula"]}\n\n'
            f'Обозначения:\n{PRIM_TEXT}\n\nТочки запроса ({len(item["public"]["queries"])} штук):\n{qs}\n\n'
            f'Вычисли f во всех точках запроса. Ответ — объект JSON: values — список целых в том же порядке; confidence — твоя '
            f'вероятность (от 0 до 1), что все значения верны; note — до 40 слов. Инструментов нет: считай в уме и проверяй себя.')


# ------------------------------------------------------------------------------------------------ вызовы и бюджет
class BudgetStop(RuntimeError):
    pass


class Budget:
    def __init__(self, cap_usd, model):
        self.cap, self.model = float(cap_usd), model
        self.spent, self.calls, self.in_tok, self.out_tok = 0.0, 0, 0, 0
        self.lock = threading.Lock()

    def cost(self, in_tok, out_tok):
        pi, po = (PRICES_LONG if in_tok > 100_000 else PRICES).get(self.model, PRICES[self.model])
        return (in_tok * pi + out_tok * po) / 1e6

    def check(self):
        with self.lock:
            if self.spent >= self.cap:
                raise BudgetStop(f'потрачено {self.spent:.4f} $ из {self.cap:.4f} $')

    def add(self, in_tok, out_tok):
        c = self.cost(in_tok, out_tok)
        with self.lock:
            self.spent += c
            self.calls += 1
            self.in_tok += in_tok
            self.out_tok += out_tok
        return c


def _clean(d, schema):
    """Проверка ответа по схеме своими руками (на случай, если формат не соблюдён)."""
    if not isinstance(d, dict):
        return None
    for k in schema['required']:
        if k not in d:
            return None
    if 'values' in d and not (isinstance(d['values'], list) and all(isinstance(v, int) and not isinstance(v, bool) for v in d['values'])):
        return None
    if 'confidence' in d:
        try:
            d['confidence'] = min(1.0, max(0.0, float(d['confidence'])))
        except (TypeError, ValueError):
            return None
    return d


class AnthropicCaller:
    """Вызов головы через официальный SDK anthropic. Ключ берёт SDK из ANTHROPIC_API_KEY; ключ нигде не печатается."""

    def __init__(self, budget, model=MODEL_DEFAULT, max_tokens=16000, effort=None, client=None, timeout_s=300.0):
        import anthropic
        self.anthropic = anthropic
        # client — только для теста с подставным сетевым слоем (test_cvo.py); в прогоне — клиент SDK с ключом из окружения
        # Тайм-аут клиента задан явно (не равен умолчанию SDK), поэтому SDK 2.18.0 не требует потокового режима при большом
        # max_tokens (_base_client._calculate_nonstreaming_timeout вызывается только при тайм-ауте по умолчанию; проверено по коду SDK).
        self.client = client or anthropic.Anthropic(max_retries=4, timeout=float(timeout_s))
        self.budget, self.model, self.max_tokens, self.effort = budget, model, max_tokens, effort
        self.fail_streak, self.lock = 0, threading.Lock()

    def __call__(self, system, user, schema, label):
        self.budget.check()
        t0 = time.time()
        rec = dict(label=label, ok=False)
        oc = {'format': {'type': 'json_schema', 'schema': schema}}
        if self.effort:
            oc['effort'] = self.effort
        kw = dict(model=self.model, max_tokens=self.max_tokens, system=system, messages=[{'role': 'user', 'content': user}])
        try:
            try:
                r = self.client.messages.create(**kw, output_config=oc)
            except TypeError:                       # старый SDK без параметра output_config — то же поле телом запроса
                r = self.client.messages.create(**kw, extra_body={'output_config': oc})
        except self.anthropic.APIStatusError as e:
            rec.update(error=f'{type(e).__name__} {e.status_code}', api_error=True, seconds=round(time.time() - t0, 2))
            with self.lock:
                self.fail_streak += 1
            return rec
        except self.anthropic.APIError as e:
            rec.update(error=type(e).__name__, api_error=True, seconds=round(time.time() - t0, 2))
            with self.lock:
                self.fail_streak += 1
            return rec
        u = r.usage
        rec.update(stop_reason=r.stop_reason, in_tok=int(u.input_tokens), out_tok=int(u.output_tokens),
                   cost=self.budget.add(int(u.input_tokens), int(u.output_tokens)), seconds=round(time.time() - t0, 2))
        text = next((b.text for b in r.content if getattr(b, 'type', '') == 'text'), None)
        if r.stop_reason == 'refusal':
            rec['error'] = 'refusal'
        elif text is None:
            rec['error'] = 'нет текста'
        else:
            try:
                d = _clean(json.loads(text), schema)
                if d is None:
                    rec.update(error='ответ не по схеме', raw=text[:1500])
                else:
                    rec.update(ok=True, data=d)
            except ValueError:
                rec.update(error='не JSON', raw=text[:1500])
        with self.lock:
            self.fail_streak = 0 if rec['ok'] else self.fail_streak + 1
        return rec


class StubCaller:
    """Заглушка API для тестов и сухого прогона: детерминированные ответы, цена по длине подсказки.
    answer(label, item) может вернуть заданный ответ (словарь data) или None (ответ по умолчанию)."""

    def __init__(self, budget, answer=None, out_tok=800):
        self.budget, self.answer, self.out_tok = budget, answer, out_tok
        self.log, self.lock, self.fail_streak = [], threading.Lock(), 0

    def __call__(self, system, user, schema, label):
        self.budget.check()
        with self.lock:
            self.log.append(dict(label=label, system=system, user=user))
        in_tok = (len(system) + len(user)) // 3
        rec = dict(label=label, ok=True, stop_reason='end_turn', in_tok=in_tok, out_tok=self.out_tok,
                   cost=self.budget.add(in_tok, self.out_tok), seconds=0.0)
        d = self.answer(label, user, schema) if self.answer else None
        if d is None:
            n = len(re.findall(r'^\s+\d+\) x = ', user, flags=re.M))
            h = int(hashlib.sha256((label + user).encode()).hexdigest()[:8], 16)
            if schema is TEXT:
                d = {'text': 'сводка заглушки'}
            elif schema is VOTE:
                d = {'vote': 'за', 'reason': 'заглушка', 'required_change': ''}
            elif schema is VALS:
                d = {'values': [0] * n, 'confidence': 0.5, 'note': 'заглушка'}
            else:
                d = {'formula': 'x', 'values': [h % 7] * n, 'confidence': 0.5, 'note': 'заглушка'}
        if isinstance(d, dict) and d.get('_api_error'):            # сбой API: вызов не оплачен (как у AnthropicCaller)
            with self.budget.lock:
                self.budget.spent -= rec['cost']
                self.budget.calls -= 1
                self.budget.in_tok -= in_tok
                self.budget.out_tok -= self.out_tok
            return dict(label=label, ok=False, error=d['_api_error'], api_error=True, seconds=0.0)
        if isinstance(d, dict) and d.get('_error'):
            rec.update(ok=False, error=d['_error'])
            rec.pop('data', None)
            return rec
        rec['data'] = _clean(dict(d), schema)
        if rec['data'] is None:
            rec.update(ok=False, error='ответ не по схеме')
        return rec


# ------------------------------------------------------------------------------------------------ ветви
def pmap(fns, workers=4):
    with ThreadPoolExecutor(max_workers=workers) as ex:
        return list(ex.map(lambda f: f(), fns))


def arm_S1(item, call):
    return call(SYS_S1, task_text(item) + '\n\n' + fmt(item), ANS, 'S1')


def arm_SK(item, call, k):
    """K независимых проходов одной головы с подсказкой четырёх линз (S4 — проход 0)."""
    u = task_text(item) + '\n\n' + fmt(item)
    return pmap([lambda i=i: call(SYS_S4, u, ANS, f'SK:{i}') for i in range(k)], workers=min(4, k))


def arm_A(item, call):
    return call(SYS_APPLY, apply_text(item), VALS, 'A')


def arm_C(item, call, rounds=1, max_votes=3):
    """Совет по протоколу council.js: раунд 1 → (сводка мозолистого тела → раунд диалога) × rounds → синтез → голосование
    (≥ 3 «за» из 4; иначе переписать и переголосовать, всего до max_votes голосований). Таймера нет (вызовы API)."""
    task = task_text(item)
    f = fmt(item)
    names = list(HEADS)
    r1 = pmap([lambda h=h: call(HEADS[h], f'{task}\n\nРаунд 1. Реши задачу с точки зрения своей специальности.\n\n{f}', ANS,
                                f'C:r1:{h}') for h in names])
    out = dict(r1=dict(zip(names, r1)), rounds=[], synth=None, votes=[], rewrites=[], status=None, final=None)
    transcript = [('Раунд 1', h, show_answer(h, rec)) for h, rec in zip(names, r1)]
    last = dict(zip(names, r1))
    for r in range(2, rounds + 2):
        replies = '\n\n'.join(show_answer(h, last[h]) for h in names)
        brief = call(CALLOSUM, f'{task}\n\nОтветы раунда {r - 1}:\n{replies}\n\nСведи: где головы согласны, где настоящее разногласие '
                               f'(формула, значения), и для КАЖДОЙ головы задай 1–2 конкретных вопроса или возражения от других голов, '
                               f'на которые она обязана ответить. До 250 слов. Ответ — объект JSON с полем text.', TEXT, f'C:brief{r}')
        btext = brief['data']['text'] if brief.get('ok') else '(сводка не получена)'
        rr = pmap([lambda h=h: call(HEADS[h], f'{task}\n\nВСЕ ОТВЕТЫ ПРЕДЫДУЩЕГО РАУНДА:\n{replies}\n\nСВОДКА МОЗОЛИСТОГО ТЕЛА:\n{btext}\n\n'
                                              f'Раунд {r}. Ответь на вопросы и возражения, адресованные тебе. Прямо скажи, с чем у других '
                                              f'согласен и с чем нет, и измени своё решение, если тебя убедили. В note — твой ответ '
                                              f'другим головам (до 120 слов).\n\n{f}', ANS, f'C:r{r}:{h}') for h in names])
        out['rounds'].append(dict(brief=brief, replies=dict(zip(names, rr))))
        transcript.append((f'Раунд {r}', 'Мозолистое тело', btext))
        transcript += [(f'Раунд {r}', h, show_answer(h, rec)) for h, rec in zip(names, rr)]
        last = {h: (rec if rec.get('ok') else last[h]) for h, rec in zip(names, rr)}
    tr = '\n\n'.join(f'## {a} — {b}\n{c}' for a, b, c in transcript)
    synth = call(CALLOSUM, f'{task}\n\nПОЛНАЯ СТЕНОГРАММА:\n{tr}\n\nСведи итог совета: окончательная формула, значения во всех точках '
                           f'запроса и уверенность совета — вероятность, что все значения верны. В note — что предложила каждая голова, '
                           f'что вошло в итог и оставшиеся несогласия (до 120 слов).\n\n{f}', ANS, 'C:synth')
    out['synth'] = synth
    current = synth['data'] if synth.get('ok') else None
    if current is None:
        out['status'] = 'сбой: синтез не получен'
        return out
    status, attempt = 'не принято', 0
    while attempt < max_votes:
        attempt += 1
        dec = (f'формула: {current["formula"]}\nзначения: {current["values"]}\nуверенность совета: {current["confidence"]}\n'
               f'пояснение: {current.get("note", "")}')
        votes = pmap([lambda h=h: call(HEADS[h], f'{task}\n\nРЕШЕНИЕ СОВЕТА НА ГОЛОСОВАНИИ (попытка {attempt}):\n{dec}\n\nПроголосуй со своей '
                                                 f'профессиональной позиции: «за», «против» или «воздерживаюсь». Коротко объясни и, если не '
                                                 f'«за», назови конкретное изменение, при котором проголосуешь «за». Ответ — объект JSON '
                                                 f'с полями vote, reason, required_change.', VOTE, f'C:vote{attempt}:{h}') for h in names])
        out['votes'].append(dict(zip(names, votes)))
        valid = [v['data'] for v in votes if v.get('ok')]
        za = sum(1 for v in valid if v['vote'] == 'за')
        if len(valid) < 4:
            status = f'сбой: голосов {len(valid)} из 4'
            break
        if za == 4:
            status = 'принято единогласно'
            break
        if za >= 3:
            status = f'принято большинством ({za} из 4)'
            break
        status = f'не принято ({za} из 4)'
        if attempt == max_votes:
            break
        vt = '\n'.join(f'{h}: {v["data"]["vote"]} — {v["data"]["reason"]} | нужно: {v["data"]["required_change"]}'
                       for h, v in zip(names, votes) if v.get('ok'))
        w = call(CALLOSUM, f'{task}\n\nРешение не набрало большинства ({za} «за» из 4). Голоса:\n{vt}\n\nПерепиши решение так, чтобы учесть '
                           f'обоснованные требования, не ломая то, за что уже голосовали «за». Верни полное новое решение.\n\n'
                           f'ТЕКУЩЕЕ РЕШЕНИЕ:\n{dec}\n\n{f}', ANS, f'C:rewrite{attempt}')
        out['rewrites'].append(w)
        if w.get('ok'):
            current = w['data']
    out['status'] = status
    out['final'] = current
    return out


def run_item(item, call, arms, k, rounds=1):
    res = dict(id=item['id'])
    t0 = time.time()
    if 'S1' in arms:
        res['S1'] = arm_S1(item, call)
    if 'A' in arms:
        res['A'] = arm_A(item, call)
    if 'SK' in arms:
        res['SK'] = arm_SK(item, call, k)
    if 'C' in arms:
        res['C'] = arm_C(item, call, rounds=rounds)
    res['seconds'] = round(time.time() - t0, 1)
    return res


def item_cost(res):
    tot = 0.0

    def walk(o):
        nonlocal tot
        if isinstance(o, dict):
            if 'cost' in o and 'label' in o:
                tot += float(o['cost'])
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(res)
    return tot


def api_errors(res):
    """Число вызовов задачи, оборванных сбоем API (после повторов SDK): HTTP-ошибка, обрыв связи, тайм-аут. Отказ головы и ответ
    не по схеме сюда не входят — это данные опыта."""
    n = 0

    def walk(o):
        nonlocal n
        if isinstance(o, dict):
            if 'label' in o and o.get('api_error'):
                n += 1
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(res)
    return n


def arm_cost(res, arm):
    return item_cost(res.get(arm)) if arm in res else 0.0


# ------------------------------------------------------------------------------------------------ сведение ответов
def valid_values(rec, n):
    d = rec.get('data') if rec and rec.get('ok') else None
    if not d or 'values' not in d or len(d['values']) != n:
        return None
    return d


def agg_point(answers, n):
    """Поточечное большинство по значениям; ничья — по сумме уверенностей сторонников, затем по меньшему значению.
    Уверенность итога — средняя уверенность голов, давших весь итоговый список; если таких нет — средняя всех годных."""
    good = [d for d in answers if d]
    if not good:
        return None
    vals = []
    for i in range(n):
        tally = {}
        for d in good:
            v = d['values'][i]
            c, s = tally.get(v, (0, 0.0))
            tally[v] = (c + 1, s + d['confidence'])
        vals.append(sorted(tally.items(), key=lambda kv: (-kv[1][0], -kv[1][1], kv[0]))[0][0])
    sup = [d['confidence'] for d in good if d['values'] == vals]
    conf = float(np.mean(sup)) if sup else float(np.mean([d['confidence'] for d in good]))
    return dict(values=vals, confidence=conf, share=len(sup) / len(good), n_valid=len(good))


def agg_vector(answers, n):
    """Большинство по целому списку значений; ничья — по сумме уверенностей, затем по первому появлению."""
    good = [d for d in answers if d]
    if not good:
        return None
    groups = {}
    for i, d in enumerate(good):
        key = tuple(d['values'])
        c, s, first = groups.get(key, (0, 0.0, i))
        groups[key] = (c + 1, s + d['confidence'], first)
    key = sorted(groups, key=lambda k_: (-groups[k_][0], -groups[k_][1], groups[k_][2]))[0]
    sup = [d['confidence'] for d in good if tuple(d['values']) == key]
    return dict(values=list(key), confidence=float(np.mean(sup)), share=len(sup) / len(good), n_valid=len(good))


def agg_grounded(answers, item, use_formula_values=False):
    """Заземление: годны только ответы, чья формула (свой интерпретатор) воспроизводит все учебные примеры; среди них —
    большинство по списку значений (или по значениям самой формулы). Нет таких — None. Правда точек запроса не используется."""
    ex = item['public']['examples']
    xs = [x for x, _ in ex]
    ys = [y for _, y in ex]
    keep = []
    for d in answers:
        if not d:
            continue
        fv = formula_values(d.get('formula', ''), xs)
        if fv is not None and fv == ys:
            if use_formula_values:
                qv = formula_values(d['formula'], item['public']['queries'])
                if qv is None:
                    continue
                d = dict(d, values=qv)
            keep.append(d)
    return agg_vector(keep, len(item['public']['queries'])) if keep else None


# ------------------------------------------------------------------------------------------------ счёт
def judge(item, d):
    """Решена ли задача ответом d (значения головы), доли верных точек внутри окна и вне, и диагностика формулы."""
    sec = item['secret']
    n = len(sec['truth'])
    if not d or len(d.get('values', [])) != n:
        return dict(solved=0, valid=0, conf=0.0, acc_in=0.0, acc_far=0.0, formula='нет ответа')
    ok = [int(a == b) for a, b in zip(d['values'], sec['truth'])]
    fin = [o for o, far in zip(ok, sec['far']) if not far]
    ffar = [o for o, far in zip(ok, sec['far']) if far]
    fstat = 'нет формулы'
    if d.get('formula') is not None:
        fv = formula_values(d['formula'], sec['grid'])
        fstat = 'не разбирается' if fv is None else ('верна' if fv == sec['grid_y'] else 'неверна')
    return dict(solved=int(all(ok)), valid=1, conf=float(d.get('confidence', 0.0)), acc_in=float(np.mean(fin)) if fin else 0.0,
                acc_far=float(np.mean(ffar)) if ffar else 0.0, formula=fstat)


def arm_outputs(item, res, best_head=None):
    """Ответы всех ветвей одной задачи, как их видит счёт: имя ветви → ответ (values, confidence[, formula]) или None."""
    n = len(item['public']['queries'])
    out = {}
    if 'S1' in res:
        out['S1'] = valid_values(res['S1'], n)
    if 'A' in res:
        out['A'] = valid_values(res['A'], n)
    if 'SK' in res:
        sk = [valid_values(r, n) for r in res['SK']]
        out['S4'] = sk[0] if sk else None
        out['SK'] = agg_point(sk, n)
        out['SK_vec'] = agg_vector(sk, n)
        out['SK_gr'] = agg_grounded(sk, item)
        out['SK_grf'] = agg_grounded(sk, item, use_formula_values=True)
        out['_SK_list'] = sk
    if 'C' in res:
        c = res['C']
        r1 = [valid_values(c['r1'][h], n) for h in HEADS]
        out['R'] = agg_point(r1, n)
        out['R_vec'] = agg_vector(r1, n)
        if c['rounds']:
            r2 = [valid_values(c['rounds'][-1]['replies'][h], n) for h in HEADS]
            out['R2'] = agg_point(r2, n)
        out['C_synth'] = valid_values(c['synth'], n) if c.get('synth') else None
        fin = c.get('final')
        out['C'] = fin if fin and len(fin.get('values', [])) == n else None
        out['C_gr'] = agg_grounded(r1 + ([valid_values(c['rounds'][-1]['replies'][h], n) for h in HEADS] if c['rounds'] else []), item)
        out['_R_list'] = r1
        if best_head:
            out['B1'] = valid_values(c['r1'][best_head], n)
    return out


def score(items, answers, best_head=None):
    """Покадровый счёт: по каждой задаче и ветви — решена ли, уверенность, доли точек, формула; плюс оракулы и цена."""
    by_id = {it['id']: it for it in items}
    rows = []
    for res in answers:
        item = by_id[res['id']]
        outs = arm_outputs(item, res, best_head)
        row = dict(id=res['id'], T=item['T'], arms={})
        for name, d in outs.items():
            if name.startswith('_'):
                continue
            row['arms'][name] = judge(item, d)
        sec = item['secret']
        for lst, nm in (('_SK_list', 'oracle_K'), ('_R_list', 'oracle_R')):
            if lst in outs:
                row[nm] = int(any(d and d['values'] == sec['truth'] for d in outs[lst]))
                vv = [tuple(d['values']) for d in outs[lst] if d]
                row[nm.replace('oracle', 'unanimous')] = int(len(vv) == len(outs[lst]) and len(set(vv)) == 1)
        row['cost'] = {a: arm_cost(res, a) for a in ('S1', 'A', 'SK', 'C') if a in res}
        if 'SK' in res:
            row['cost']['per_pass'] = float(np.mean([r.get('cost', 0.0) for r in res['SK']])) if res['SK'] else 0.0
        if 'C' in res:
            row['C_status'] = res['C'].get('status')
        rows.append(row)
    return rows


def paired_m4(rows, a, b, n_boot=10000, z=1.96, seed=20261209):
    """Разность долей решённых a − b парно по задачам; интервал M4: точка ± z·ст. откл. повторов бутстрепа
    (CLAUDE.md, «Статистика»); бутстреп по задачам внутри шаблонов. Плюс точный двусторонний знаковый тест по несовпавшим парам."""
    d = [(r['T'], r['arms'][a]['solved'] - r['arms'][b]['solved']) for r in rows if a in r['arms'] and b in r['arms']]
    if not d:
        return None
    rng = np.random.default_rng(seed)
    by_t = {}
    for t, v in d:
        by_t.setdefault(t, []).append(v)
    point = float(np.mean([v for _, v in d]))
    reps = []
    for _ in range(n_boot):
        s, n = 0.0, 0
        for t, vs in by_t.items():
            idx = rng.integers(0, len(vs), len(vs))
            s += float(np.sum(np.asarray(vs)[idx]))
            n += len(vs)
        reps.append(s / n)
    sd = float(np.std(reps, ddof=1))
    plus = sum(1 for _, v in d if v > 0)
    minus = sum(1 for _, v in d if v < 0)
    from math import comb
    m = plus + minus
    p = 1.0 if m == 0 else min(1.0, 2 * sum(comb(m, i) for i in range(0, min(plus, minus) + 1)) / 2 ** m)
    return dict(n=len(d), point=point, sd_boot=sd, lo=point - z * sd, hi=point + z * sd, plus=plus, minus=minus, p_sign_exact=p)


def summary(rows):
    arms = sorted({a for r in rows for a in r['arms']})
    out = {}
    for a in arms:
        rs = [r['arms'][a] for r in rows if a in r['arms']]
        sol = np.array([x['solved'] for x in rs], float)
        conf = np.array([x['conf'] for x in rs], float)
        out[a] = dict(n=len(rs), solved=float(sol.mean()), valid=float(np.mean([x['valid'] for x in rs])),
                      ignorance=float(1 - sol.mean()), self_deception=float(np.mean(np.maximum(0.0, conf - sol))),
                      conf_mean=float(conf.mean()), brier=float(np.mean((conf - sol) ** 2)),
                      acc_in=float(np.mean([x['acc_in'] for x in rs])), acc_far=float(np.mean([x['acc_far'] for x in rs])),
                      formula={k: sum(1 for x in rs if x['formula'] == k) for k in ('верна', 'неверна', 'не разбирается', 'нет формулы', 'нет ответа')})
    for nm in ('oracle_K', 'oracle_R', 'unanimous_K', 'unanimous_R'):
        v = [r[nm] for r in rows if nm in r]
        if v:
            out[nm] = float(np.mean(v))
    costs = {}
    for r in rows:
        for k, v in r['cost'].items():
            costs.setdefault(k, []).append(v)
    out['cost_mean'] = {k: float(np.mean(v)) for k, v in costs.items()}
    return out


# ------------------------------------------------------------------------------------------------ команды
def cmd_gen(a):
    lo, hi = (int(x) for x in a.seeds.split(':'))
    items = []
    for T in a.templates.split(','):
        for s in range(lo, hi + 1):
            items.append(make_item(T, s, n0=a.n0))
    json.dump(dict(items=items, n0=a.n0), open(a.out, 'w', encoding='utf-8'), ensure_ascii=False)
    print(f'задач: {len(items)}; примеров: {[it["gen"]["n_examples"] for it in items]}')


def load_items(path):
    return json.load(open(path, encoding='utf-8'))['items']


def versions():
    v = dict(python=sys.version.split()[0], numpy=np.__version__)
    try:
        import anthropic
        v['anthropic'] = anthropic.__version__
    except ImportError:
        pass
    return v


def cmd_run(a):
    items = load_items(a.items)
    if a.limit:
        items = items[:a.limit]
    arms = a.arms.split(',')
    model = a.model
    budget = Budget(a.cap_usd, model)
    out = dict(model=model, commit=os.environ.get('GITHUB_SHA', ''), error=None, versions=versions(), seconds=0.0,
               cap_usd=a.cap_usd, arms=arms, k=a.k, rounds=a.rounds, stub=bool(a.stub), max_tokens=a.max_tokens,
               timeout_s=a.timeout_s, effort=a.effort, answers=[])
    if os.path.exists(a.out):
        prev = json.load(open(a.out, encoding='utf-8'))
        if (prev.get('arms') == arms and prev.get('k') == a.k and prev.get('model') == model and prev.get('rounds') == a.rounds
                and prev.get('max_tokens', 16000) == a.max_tokens and prev.get('effort') == a.effort):
            out['answers'] = prev.get('answers', [])
            out['discarded'] = prev.get('discarded', [])
            budget.spent = float(prev.get('spent_usd', 0.0))
            budget.calls = int(prev.get('calls', 0))
            budget.in_tok = int(prev.get('tokens', {}).get('input', 0))
            budget.out_tok = int(prev.get('tokens', {}).get('output', 0))
    done = {r['id'] for r in out['answers']}
    call = StubCaller(budget) if a.stub else AnthropicCaller(budget, model=model, max_tokens=a.max_tokens, timeout_s=a.timeout_s,
                                                                    effort=a.effort)
    lock = threading.Lock()
    t0 = time.time()
    costs = [item_cost(r) for r in out['answers']]

    def save():
        out['seconds'] = round(time.time() - t0, 1)
        out['spent_usd'] = budget.spent
        out['calls'] = budget.calls
        out['tokens'] = dict(input=budget.in_tok, output=budget.out_tok)
        tmp = a.out + '.tmp'
        json.dump(out, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False)
        os.replace(tmp, a.out)

    def one(item):
        if item['id'] in done:
            return
        with lock:
            est = float(np.mean(costs)) if costs else a.est_item_usd
            if out['error'] or budget.spent + est > budget.cap:
                out['error'] = out['error'] or f'предел трат: потрачено {budget.spent:.4f} $, следующая задача ≈ {est:.4f} $'
                return
            if getattr(call, 'fail_streak', 0) >= 8:
                out['error'] = 'восемь сбоев вызовов подряд — прогон остановлен'
                return
        try:
            res = run_item(item, call, arms, a.k, rounds=a.rounds)
        except BudgetStop as e:
            with lock:
                out['error'] = f'предел трат внутри задачи {item["id"]}: {e}'
            return
        with lock:
            nerr = api_errors(res)
            if nerr:
                # Задача со сбоем API не пишется и будет сделана заново при следующем запуске: сбой связи не должен считаться
                # промахом ветви (у совета вызовов больше — смещение против него). Траты учтены. Правило — в DESIGN.md, §8.
                out.setdefault('discarded', []).append(dict(id=item['id'], api_errors=nerr, cost=item_cost(res)))
                save()
                print(f'{item["id"]}: сбоев API {nerr} — задача не записана, {item_cost(res):.4f} $', flush=True)
                return
            out['answers'].append(res)
            costs.append(item_cost(res))
            save()
            print(f'{item["id"]}: {res["seconds"]} с, {item_cost(res):.4f} $, всего {budget.spent:.4f} $', flush=True)

    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        list(ex.map(one, items))
    save()
    print(f'готово: задач {len(out["answers"])}, вызовов {budget.calls}, потрачено {budget.spent:.4f} $ из {budget.cap} $; '
          f'ошибка: {out["error"]}')


def cmd_score(a):
    items = load_items(a.items)
    ans = json.load(open(a.answers, encoding='utf-8'))
    rows = score(items, ans['answers'], best_head=a.best_head)
    res = dict(rows=rows, summary=summary(rows))
    pairs = [('C', 'SK'), ('C', 'S4'), ('C', 'S1'), ('C', 'R'), ('R2', 'R'), ('C', 'R2'), ('SK', 'S4'), ('S4', 'S1'), ('C', 'SK_vec')]
    res['paired'] = {f'{x}-{y}': paired_m4(rows, x, y) for x, y in pairs}
    json.dump(res, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps(res['summary'], ensure_ascii=False, indent=1))
    print(json.dumps(res['paired'], ensure_ascii=False, indent=1))


def main(argv=None):
    ap_ = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap_.add_subparsers(dest='cmd', required=True)
    g = sub.add_parser('gen')
    g.add_argument('--templates', required=True)
    g.add_argument('--seeds', required=True)
    g.add_argument('--n0', type=int, default=20)
    g.add_argument('--out', required=True)
    r = sub.add_parser('run')
    r.add_argument('--items', required=True)
    r.add_argument('--arms', default='S1,SK,C,A')
    r.add_argument('--k', type=int, default=8)
    r.add_argument('--rounds', type=int, default=1)
    r.add_argument('--cap-usd', type=float, required=True)
    r.add_argument('--est-item-usd', type=float, default=0.08)
    r.add_argument('--model', default=MODEL_DEFAULT)
    r.add_argument('--max-tokens', type=int, default=16000)
    r.add_argument('--timeout-s', type=float, default=300.0)
    # Глубина мышления (output_config.effort; у Haiku 5.5 — low…max, по умолчанию medium). Не задан — поле не передаётся.
    r.add_argument('--effort', default=None, choices=['low', 'medium', 'high', 'xhigh', 'max'])
    r.add_argument('--workers', type=int, default=4)
    r.add_argument('--limit', type=int, default=0)
    r.add_argument('--stub', action='store_true')
    r.add_argument('--out', required=True)
    s = sub.add_parser('score')
    s.add_argument('--items', required=True)
    s.add_argument('--answers', required=True)
    s.add_argument('--best-head', default=None)
    s.add_argument('--out', required=True)
    a = ap_.parse_args(argv)
    {'gen': cmd_gen, 'run': cmd_run, 'score': cmd_score}[a.cmd](a)


if __name__ == '__main__':
    main()
