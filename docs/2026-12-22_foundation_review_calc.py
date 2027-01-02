#!/usr/bin/env python3
"""Расчёты к docs/2026-12-22_foundation_review.md, его приложению и дополнению «второй замер».

Запуск: python3 docs/2026-12-22_foundation_review_calc.py [--check] [--quotes]
Пишет рядом *_calc.json; --check сверяет готовый json с пересчётом.
--quotes ищет каждую «цитату» разбора, приложения и дополнения в тех строках книги, на которые ссылается та же строка текста.
Каждый блок отделяет ДАННЫЕ (источник) от ДОПУЩЕНИЙ.
"""
import json
import math
import os
import re
import sys
from statistics import NormalDist

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "2026-12-22_foundation_review_calc.json")
N = NormalDist()

# --- Таблица дожития: США, период 2022 и 2019, число доживших из 100 000 и остаток жизни.
# Источник: Human Mortality Database, файл fltper_1x1 / mltper_1x1 («Last modified: 05 Sep 2024»),
# взят из пакета PyPI lifetables 0.0.12. Среднее по стране, не «здоровые».
LX = {
    ("ж", 2019): {30: (98600, 52.45), 45: (96759, 38.28), 48: (96136, 35.52), 60: (91411, 25.0), 63: (89380, 22.53),
                  70: (83010, 16.97), 77: (72173, 11.95), 78: (70098, 11.29), 80: (65498, 10.01), 88: (39696, 5.72)},
    ("ж", 2022): {30: (98415, 51.35), 45: (96157, 37.35), 48: (95433, 34.62), 60: (90220, 24.22), 63: (87990, 21.8),
                  70: (80883, 16.39), 77: (69465, 11.46), 78: (67267, 10.81), 80: (62312, 9.59), 88: (35947, 5.51)},
    ("м", 2019): {60: (85579, 21.99), 70: (73042, 14.83), 78: (57059, 9.78), 88: (26671, 4.92), 96: (5134, 2.73)},
    ("м", 2022): {60: (83288, 21.25), 70: (69927, 14.27), 78: (53534, 9.34), 88: (23149, 4.78), 96: (4179, 2.69)},
}


def survive(sex, year, age, years):
    t = LX[(sex, year)]
    return t[age + years][0] / t[age][0]


def fertility():
    """Гл. 16 §11: «0,7 уполовинивается», «3,0 утраивается», «через 4–5 поколений крошечная группа есть общество»."""
    repl = 2.1  # замещение, обычное округление
    f = lambda tfr, keep=1.0: tfr * keep / repl
    r = {"замещение": repl, "0.7: во сколько раз за поколение": f(0.7), "3.0: во сколько раз за поколение": f(3.0),
         "отношение 3.0 к 0.7": 3.0 / 0.7, "порог удержания при 3.0": repl / 3.0}
    start, around = 10_000, 100_000_000  # допущение: 10 тысяч внутри страны в 100 миллионов
    for keep in (1.0, 0.85, 0.7, 0.2):
        for g in (4, 5):
            a, b = start * f(3.0, keep) ** g, around * f(0.7) ** g
            r[f"удержание {keep}, поколений {g}: рост группы, раз"] = f(3.0, keep) ** g
            r[f"удержание {keep}, поколений {g}: доля в стране"] = a / (a + b)
            if keep == 1.0:
                r[f"удержание {keep}, поколений {g}: группа, человек"] = a
                r[f"поколений {g}: осталось от 100 млн, человек"] = b
    # 2,0 — светские израильтянки (1,96 в 2020–2022, сниппет); 2,5 — если исполнится каждое желание:
    # личный идеал женщин 42–50 лет в десяти странах 2,19–2,65 (Lazzari и Beaujouan 2026)
    for tfr in (2.0, 2.19, 2.5, 2.65):
        r[f"{tfr}: во сколько раз за поколение"] = f(tfr)
        for g in (4, 5):
            r[f"{tfr}, поколений {g}: группа, человек из {start}"] = start * f(tfr) ** g
    # сколько поколений до половины страны, если удержание полное и соседи всё время на 0,7
    ratio, g = around / start, 0
    while ratio > 1:
        ratio /= f(3.0) / f(0.7)
        g += 1
    r["поколений до половины страны (удержание 1, соседи всегда 0,7)"] = g
    return r


def apex():
    """Гл. 5 §4-бис и гл. 7 §2.4-бис: возраст вершины и 18 лет детства."""
    r = {}
    for sex, year, age in (("ж", 2022, 30), ("ж", 2022, 60), ("ж", 2022, 70), ("ж", 2019, 70), ("м", 2022, 78), ("м", 2022, 70)):
        r[f"{sex} {age} лет, таблица {year}: прожить ещё 18 лет"] = survive(sex, year, age, 18)
        r[f"{sex} {age} лет, таблица {year}: остаток жизни, лет"] = LX[(sex, year)][age][1]
    r["ж 70 лет, 2022: прожить ещё 7 лет"] = survive("ж", 2022, 70, 7)
    r["ж 70 лет, 2022: прожить ещё 10 лет"] = survive("ж", 2022, 70, 10)
    return r


def slow_signal():
    """Гл. 1 M9, гл. 7: сигнал «кто вырос» приходит через 25 лет, деньги решают сегодня. Все ставки — допущения."""
    T, r = 25, {}
    for close in (0.05, 0.10):
        alive = (1 - close) ** T
        r[f"закрытие {close:.0%} узлов в год: доживут до первого сигнала"] = alive
        r[f"закрытие {close:.0%}, дисконт 5% в год: вес исхода через 25 лет в сегодняшнем решении"] = alive / 1.05 ** T
    r["раундов отбора по M9 за столетие"] = 100 / T
    r["шагов партнёра-ИИ на один шаг сети (новая модель раз в год — допущение)"] = T
    return r


def binom_cdf(k, n, p):
    return sum(math.comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(k + 1))


def clopper(k, n, a=0.05):
    def solve(f, lo, hi):
        for _ in range(200):
            m = (lo + hi) / 2
            lo, hi = (m, hi) if f(m) else (lo, m)
        return (lo + hi) / 2
    low = 0.0 if k == 0 else solve(lambda p: 1 - binom_cdf(k - 1, n, p) < a / 2, 0, 1)
    high = 1.0 if k == n else solve(lambda p: binom_cdf(k, n, p) > a / 2, 0, 1)
    return low, high


def sample():
    """Сколько выпускников нужно, чтобы M9 отличил один узел от другого (двусторонний уровень 5 %, мощность 80 %)."""
    def n(p, q):
        m = (p + q) / 2
        za, zb = N.inv_cdf(0.975), N.inv_cdf(0.8)
        return math.ceil((za * math.sqrt(2 * m * (1 - m)) + zb * math.sqrt(p * (1 - p) + q * (1 - q))) ** 2 / (p - q) ** 2)
    lo, hi = clopper(3, 30)
    return {"плохих исходов 10 % против 20 %: выпускников на узел": n(0.10, 0.20),
            "плохих исходов 10 % против 15 %: выпускников на узел": n(0.10, 0.15),
            "узел с 3 плохими из 30: нижняя граница 95 %": lo, "узел с 3 плохими из 30: верхняя граница 95 %": hi}


def blanket():
    """Гл. 15 §2: «условная независимость означает: по вышедшему наружу нельзя восстановить внутреннее». Контрпример."""
    k = 16
    p = {(x, x, x): 1 / k for x in range(k)}  # внутри X; одеяло B = X; наружу Y = B

    def ent(idx):
        m = {}
        for s, v in p.items():
            key = tuple(s[i] for i in idx)
            m[key] = m.get(key, 0) + v
        return -sum(v * math.log2(v) for v in m.values())
    i_xy = ent([0]) + ent([2]) - ent([0, 2])
    i_xy_b = ent([0, 1]) + ent([1, 2]) - ent([0, 1, 2]) - ent([1])
    return {"I(внутри; снаружи | одеяло), бит": abs(i_xy_b), "I(внутри; снаружи), бит": i_xy, "H(внутри), бит": ent([0])}


def filter_limit():
    """Гл. 15 §4: «не лечится ничем, ни расширением канала». Простейшая неустойчивая система x' = 1,5·x.
    Ошибка на шаг растёт в 1,5 раза и делится каналом на 2^R: порог R = log2(1,5)."""
    a, r = 1.5, {"порог, бит на шаг": math.log2(1.5)}
    for bits in (0.0, 0.5, 1.0, 2.0):
        e = 1.0
        for _ in range(40):
            e *= a / 2**bits
        r[f"канал {bits} бит: ошибка через 40 шагов (была 1)"] = e
    return r


def two_measures():
    """Гл. 8 §1: тест 1 — «ИИ подстраивается, ребёнок им командует». Замер 2 — «ребёнок растёт и без него».
    Четыре клетки; примеры — толкование."""
    ex = {(True, True): "леса", (True, False): "льстец", (False, True): "строгий учитель; книга, которая под ребёнка не меняется",
          (False, False): "клетка"}
    return {ex[c]: {"тест 1 пропускает": c[0], "замер 2 пропускает": c[1], "тест 1 ошибается": c[0] != c[1]} for c in ex}


def within_child():
    """Дополнение «второй замер»: сколько нужно детей (уровень 5 %, мощность 80 %).
    Внутри ребёнка — две темы, жребий решает, какую учить с ИИ; между группами — две версии ИИ на разных детях, число в каждой группе.
    Допущение: разброс 1 (разность двух тем у ребёнка; оценка в группе) в единицах ст. откл. оценки."""
    za, zb = N.inv_cdf(0.975), N.inv_cdf(0.8)
    k, r = (za + zb) ** 2, {}
    for d in (0.1, 0.2, 0.3, 0.5):
        r[f"эффект {d} ст. откл.: детей, две темы у ребёнка"] = math.ceil(k / d**2)
        r[f"эффект {d} ст. откл.: детей в каждой из двух групп"] = math.ceil(2 * k / d**2)
    for n in (20, 100):
        m = 0.2 * math.sqrt(n)
        r[f"эффект 0.2, детей {n}, две темы: мощность"] = 1 - N.cdf(za - m) + N.cdf(-za - m)
    return r


def child_growth():
    """Дополнение: «вырос за год» — не довод за ИИ. Рост чтения за год, ст. откл. (Bloom и др. 2008, сниппет): 0,36 от 3-го к 4-му классу, 0,19 от 9-го к 10-му.
    Допущения: надёжность теста 0,8 для группы и 0,9 для одного ребёнка, рост у детей разнится на 0,3, ошибки восьми умений независимы."""
    group = N.cdf(0.36 / 2 / math.sqrt((0.3**2 + 2 * (1 - 0.8)) / 50))
    one = N.cdf(-0.19 / math.sqrt(2 * (1 - 0.9)))
    return {"ИИ съел половину роста 0,36: средний «сам» по 50 детям всё равно вырос": group,
            "настоящий рост 0,19: у одного ребёнка тест покажет падение": one,
            "то же: упадёт хоть одно умение из восьми": 1 - (1 - one) ** 8}


def outsiders():
    """Пятая дыра: двое внешних взрослых у каждого ребёнка. Дети — «десятки тысяч» (16:216), взято 30 000.
    Допущение: взрослых в сети столько же, сколько детей, встреча раз в квартал."""
    kids = 30_000
    return {"мест на 30 000 детей": 2 * kids, "встреч в год": 2 * kids * 4, "подопечных на одного взрослого": 2 * kids / kids,
            "усыновление, Германия 2025: заявок на одного ребёнка (3187 и 642, Destatis, сниппет)": 3187 / 642}


def village():
    """Приложение И. Цена: Квинсленд, ответ парламента № 784-2023 (сниппет), австралийских долларов на ребёнка в год.
    Шансы родить троих и больше против светских: exp(коэффициент) из таблицы 3 Okun 2017, модели 1 и 6 (модель 6 учитывает идеальный размер семьи и возраст начала).
    Донор яйцеклетки: госпитализации на 4052 процедуры, Bodri и др. 2008 (аннотация): 14 после забора и 11 от гиперстимуляции."""
    return {"дом с персоналом против семьи, раз": 420_548 / 30_660,
            "ультраортодоксальные: шансы, раз": math.exp(3.54), "они же, если учесть идеал семьи": math.exp(2.28),
            "религиозные: шансы, раз": math.exp(1.77), "они же, если учесть идеал семьи (религиозные)": math.exp(0.69),
            "донор яйцеклетки: госпитализаций": 14 + 11, "донор яйцеклетки: доля процедур": (14 + 11) / 4052}


def reply_speed():
    """Гл. 4: «среда — это и есть протокол». Сколько ходов успевает партнёр за один наш шаг в 25 лет.
    Срок ответа: продавец — квартал (07:333), соседи — «месяцами» (02:248), взято полгода; закон и ИИ — год, моё допущение."""
    return {who: 25 / years for who, years in (("продавец, квартал", 0.25), ("соседние узлы, полгода", 0.5), ("закон, год", 1.0), ("ИИ, год", 1.0))}


def long_trace():
    """Гл. 1 M9 и гл. 11 §9: когда M9 увидит то, что назвал замковым камнем, — сам вырастил ребёнка.
    Допущения: первые дети в 2028 (11:146), первый свой ребёнок в 25–33 года, вырастить — 18–20 лет."""
    return {"выпускник родил: первый год": 2028 + 25, "выпускник родил: последний год": 2028 + 33,
            "выпускник вырастил: первый год": 2028 + 25 + 18, "выпускник вырастил: последний год": 2028 + 33 + 20}


def node_falls():
    """Доля детей, которые до 18 лет застанут падение своего узла. Допущение: риск каждый год один и тот же."""
    return {f"гибнет {round(100 * r)} % узлов в год": 1 - (1 - r) ** 18 for r in (0.02, 0.05, 0.10)}


def nodes_per_method():
    """Гл. 4: «правильное найдёт она». Сколько узлов на каждую методику, чтобы отличить 60 % хороших исходов от 50 % (уровень 5 %, мощность 80 %).
    Число держится на двух допущениях: сколько выпускников на узел и насколько похожи дети одного узла."""
    p, q = 0.6, 0.5
    mid, za, zb = (p + q) / 2, N.inv_cdf(0.975), N.inv_cdf(0.8)
    n = (za * math.sqrt(2 * mid * (1 - mid)) + zb * math.sqrt(p * (1 - p) + q * (1 - q))) ** 2 / (p - q) ** 2
    need = lambda m, icc: math.ceil(n * (1 + (m - 1) * icc) / m)
    r = {f"выпускников на узел {m}, похожесть {icc}: узлов": need(m, icc) for m, icc in ((50, 0.05), (10, 0.05), (50, 0.2))}
    for c in (0.05, 0.10):
        r[f"сколько узлов нужно на старте, чтобы дожили {need(50, 0.05)}, если гибнет {c:.0%} в год"] = round(need(50, 0.05) / (1 - c) ** 25)
    return r


def erased():
    """Гл. 8 §2: «оставшееся валидно». Плохих дней 30 %; плохие стирают чаще хороших (два примера, оба — допущения)."""
    r = {"плохих дней было": 0.3}
    for eb, eg in ((0.7, 0.2), (0.5, 0.3)):
        kept_bad, kept_good = 0.3 * (1 - eb), 0.7 * (1 - eg)
        r[f"стирают {eb:.0%} плохих и {eg:.0%} хороших: плохих среди оставленных"] = kept_bad / (kept_bad + kept_good)
    return r


def donor_share():
    """Гл. 1 M7: «доля физически не может убежать». Надбавка донора оплачивает чужих детей.
    Худший случай: чужих детей оплачивает только фонд. Тогда доля p встаёт там, где множитель цены f(p) = 1/p.
    Книга кривую не даёт («эмпирические, уточняются сетью», 01:151); f = 1 + k·p² — допущение."""
    def stop(k):
        lo, hi = 0.0, 1.0
        for _ in range(200):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if mid * (1 + k * mid * mid) < 1 else (lo, mid)
        return lo
    # проверка прямым счётом: донор берёт по ребёнку, надбавка копится, на каждую базовую цену — один чужой ребёнок
    own, other, fund = 1, 0, 0.0
    for _ in range(200_000):
        p = own / (own + other)
        fund += p * p  # f(p) - 1 при k = 1
        own += 1
        while fund >= 1:
            fund -= 1
            other += 1
    return {**{f"доля при цене 1 + {k}·p²": stop(k) for k in (1, 10, 100)}, "k = 1 прямым счётом": own / (own + other),
            "множитель цены, чтобы держать 10 %": 1 / 0.10}


def homeless(d, ids):
    """У каждой находки, чужой и моей, есть судьба: место в текстах, и оно существует, — или «снято» с причиной."""
    app, main, second = (open(os.path.join(HERE, f), encoding="utf8").read() for f in (
        "2026-12-22_foundation_review/appendix.md", "2026-12-22_foundation_review.md", "2026-12-22_foundation_second_measure.md"))
    rows = app[app.index("## Е. Строки"):app.index("## Ж. Факты")]
    for x in ids:
        fate = d["судьба"][x]
        if fate.startswith("снято: "):
            continue
        for place in fate.split(", снято")[0].split("; "):
            m = re.fullmatch(r"разбор §(\d)(?:, п\. (\d))?|дополнение §(\d+)|([А-М])(?:(\d+)|, мелочи)?", place)
            assert m, f"находка {x}: не понял место «{place}»"
            sec, item, extra, letter, num = m.groups()
            if sec:
                body = re.split(r"(?m)^## ", main)[int(sec)]
                ok = body.startswith(sec + ".") and (item is None or re.search(rf"(?m)^{item}\. \*\*", body))
            elif extra:
                ok = f"## {extra}. " in second
            elif num:
                ok = f"| {num} |" in rows if letter == "Е" else f"### {letter}{num}. " in app or f"**{letter}{num}. " in app
            else:
                ok = f"## {letter}. " in app
            assert ok, f"находка {x}: в текстах нет места «{place}»"


def readers():
    """Приложение, «Против меня»: кто что пропустил. Совпадения — вручную, в compare.json; здесь только счёт."""
    d = json.load(open(os.path.join(HERE, "2026-12-22_foundation_review", "compare.json"), encoding="utf8"))
    logic, mech = d["L"], d["E"]

    def missed(items, key):
        full = [x for x in items if items[x].get(key)]
        part = [x for x in items if x not in full and items[x].get(key + "~")]
        return len(full), len(part), len(items) - len(full) - len(part)

    homeless(d, [*logic, *mech, *(f"K{i}" for i in range(1, 70))])
    back = {e: {k: [x for x in logic if e in logic[x].get(k, [])] for k in ("E", "E~")} for e in mech}
    a, b = missed(logic, "K"), missed(mech, "K")
    e_missed, l_missed = missed(logic, "E")[2], missed(back, "E")[2]
    return {"находок читателей": len(logic) + len(mech), "были у меня": a[0] + b[0], "частично": a[1] + b[1], "я пропустил": a[2] + b[2],
            "доля, которую пропустил я": (a[2] + b[2]) / (len(logic) + len(mech)),
            "доля находок логика, не увиденных механиком": e_missed / len(logic),
            "доля находок механика, не увиденных логиком": l_missed / len(mech)}


def percolation():
    """Гл. 6 §6: «живая сеть держится на границе перколяции: связна». Случайный граф на пороге: средняя степень 1, доля узлов без связей e⁻¹."""
    return {"на пороге: узлов без единой связи": math.exp(-1)}


def build():
    return {"кто что пропустил": readers(), "порог перколяции": percolation(), "скорость ответа": reply_speed(), "календарь M9": long_trace(), "падение узла": node_falls(), "узлов на методику": nodes_per_method(),
            "стирание": erased(), "доля донора": donor_share(),
            "рождаемость": fertility(), "возраст вершины": apex(), "медленный сигнал": slow_signal(),
            "выборка": sample(), "одеяло": blanket(), "предел фильтра": filter_limit(), "два замера": two_measures(), "сколько нужно детей": within_child(), "рост без ИИ": child_growth(), "внешние взрослые": outsiders(), "деревня: цена и дети": village()}


def close(a, b):
    if isinstance(a, dict):
        return isinstance(b, dict) and a.keys() == b.keys() and all(close(a[k], b[k]) for k in a)
    if isinstance(a, float) or isinstance(b, float):
        return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-12)
    return a == b


BOOK = os.path.join(HERE, "..", "examples", "2026-09-24_linguistics_zipf", "sources", "foundation_1.3", "ru")
TEXTS = ("2026-12-22_foundation_review.md", "2026-12-22_foundation_second_measure.md", "2026-12-22_foundation_review/appendix.md")


def plain(s):
    """Без разметки, кавычек и разницы тире: сравниваем слова, а не оформление."""
    s = re.sub(r"[*`«»„“”\"]", "", s.replace("\u00a0", " ")).replace("–", "-").replace("—", "-").replace("ё", "е")
    return re.sub(r"\s+", " ", s).strip().lower()


def quotes():
    """Возвращает (сколько цитат найдено, ненайденные, найденные не у ближайшей ссылки).
    Ненайденное — либо пересказ, либо не цитата: смотреть глазами. Ближайшая ссылка — первая группа ссылок после цитаты или последняя перед ней."""
    book = {f[:2]: open(os.path.join(BOOK, f), encoding="utf8").read().split("\n") for f in os.listdir(BOOK) if f.endswith(".md")}
    found, missed, far = 0, [], []
    ref = r"`(\d\d):(\d+)(?:[–-](\d+))?`"
    for name in TEXTS:
        for i, line in enumerate(open(os.path.join(HERE, name), encoding="utf8").read().split("\n"), 1):
            refs = [(c, int(a), int(b or a)) for c, a, b in re.findall(ref, line)]
            if not refs:
                continue
            for c, a, b in refs:
                assert c in book and 1 <= a <= b <= len(book[c]), f"{name}:{i}: нет строки {c}:{a}"
            around = " ¶ ".join(plain(s) for c, a, b in refs for s in book[c][a - 1:b])
            for m in re.finditer(r"«([^»]+)»", line):
                q = m.group(1)
                after = re.search(r"%s(?:(?:,| и| ↔|, а)? ?%s)*" % (ref, ref), line[m.end():])
                before = list(re.finditer(ref, line[:m.start()]))
                near = re.findall(ref, after.group(0)) if after else []
                near += [before[-1].groups()] if before else []
                close_text = " ¶ ".join(plain(s) for c, a, b in near for s in book[c][int(a) - 1:int(b or a)])
                for part in re.split(r"…", q):
                    part = plain(part).strip(" .,;:!?-")
                    if len(part) < 4:
                        continue
                    if part in around:
                        found += 1
                        if part not in close_text:
                            far.append(f"{name}:{i}: {part}")
                    else:
                        missed.append(f"{name}:{i}: {part}")
    return found, missed, far


if __name__ == "__main__":
    if "--quotes" in sys.argv:
        n, miss, far = quotes()
        print("цитат найдено:", n, "| не найдено:", len(miss), "| найдено, но не у ближайшей ссылки:", len(far))
        for m in miss:
            print("   нет:", m)
        for m in far:
            print("   далеко:", m)
        sys.exit(0)
    res = build()
    # проверки, не зависящие от текста
    assert abs(res["выборка"]["плохих исходов 10 % против 20 %: выпускников на узел"] - 199) <= 1
    assert res["одеяло"]["I(внутри; снаружи | одеяло), бит"] < 1e-9 and abs(res["одеяло"]["I(внутри; снаружи), бит"] - 4) < 1e-9
    assert res["предел фильтра"]["канал 0.5 бит: ошибка через 40 шагов (была 1)"] > 1 > res["предел фильтра"]["канал 1.0 бит: ошибка через 40 шагов (была 1)"]
    assert abs(res["доля донора"]["доля при цене 1 + 1·p²"] - res["доля донора"]["k = 1 прямым счётом"]) < 0.01
    if "--check" in sys.argv:
        ok = close(json.load(open(OUT, encoding="utf8")), json.loads(json.dumps(res, ensure_ascii=False)))
        print("json сходится с пересчётом" if ok else "РАСХОЖДЕНИЕ json и пересчёта")
        sys.exit(0 if ok else 1)
    json.dump(res, open(OUT, "w", encoding="utf8"), ensure_ascii=False, indent=1)
    for k, v in res.items():
        print("##", k)
        for a, b in v.items():
            print("  ", a, ":", round(b, 4) if isinstance(b, float) else b)
