"""Задание учебного дня школы Ноя из шаблона docs/school/jobs/school_day.sh (запуск — из корня репозитория).

python3 docs/school/jobs/make_day.py NN PREV PREVSUM REF SUBJ GROWS MIN          — пишет gha_par/school_dNN.sh
python3 docs/school/jobs/make_day.py --check NN PREV PREVSUM REF SUBJ GROWS MIN  — сверяет готовое задание с шаблоном
python3 docs/school/jobs/make_day.py --chain NN PREV PREVSUM REF SUBJ GROWS MIN  — сверяет смысл параметров (SCHOOL р2 № 6)

  NN       номер дня;
  PREV     состояние конца прошлого дня (gha_out/school_dMM/state);
  PREVSUM  сводка прошлого дня для правила смены предмета (README §8.2);
  REF      мозг на телефоне — опора ворот (README §8.1);
  SUBJ     число открытых предметов;
  GROWS    рост на входе в предмет (NOAH_GROWS);
  MIN      бюджет жизни в минутах.

Строка 3 шаблона (как заполнять шаблон) заменяется пометкой генератора; --check её не сверяет.
--chain: PREV — конец дня NN−1, PREVSUM — его сводка (пересчёт _v2, если есть; если задание пересчёта есть, а сводки нет — расхождение,
SCHOOL р3 № 10) того же мозга; SUBJ — предмет и смена из сводки
(README §8.2); REF — мозг на телефоне из docs/school/phone_brain.txt, и страница читает его выгрузку (ровно одна строка const SRC='…'
страницы оканчивается путём выгрузки; SCHOOL р3 № 11); GROWS — вчерашний рост,
новые — только на входе в открытые предметы; MIN — от 60 до 155 (предохранитель; день — 450 дней жизни).
Дни 2 и 3 сделаны той же логикой из черновика сессии (пометка в их строке 3 — «scratchpad make_day.py»);
--check с их параметрами из журнала даёт «совпадает» (16.12.2026).
"""
import re
import sys

T = "docs/school/jobs/school_day.sh"
PHONE, PAGE = "docs/school/phone_brain.txt", "apps/phone/index.html"


def render(NN, PREV, PREVSUM, REF, SUBJ, GROWS, MIN):
    s = open(T, encoding="utf-8").read()
    L = s.split("\n")
    assert L[1].startswith("# Шаблон учебного дня школы Ноя") and L[2].startswith("# В gha_par/school_dNN.sh копируется")
    L[1] = L[1].replace("# Шаблон учебного дня школы Ноя", f"# Школа Ноя, учебный день {int(NN)}")
    L[2] = "# Задание сделано из шаблона docs/school/jobs/school_day.sh (docs/school/jobs/make_day.py)."
    s = "\n".join(L)
    for k, v in (("__PREVSUM__", PREVSUM), ("__PREV__", PREV), ("__REF__", REF), ("__SUBJ__", SUBJ), ("__GROWS__", GROWS), ("__MIN__", MIN)):
        assert k in s, k
        s = s.replace(k, v)
    left = re.findall(r"__[A-Z]+__", s)
    assert not left, ("незаменённое место", left)
    return s


def grows(x):
    return {int(a): int(b) for a, b in (t.split(":") for t in x.split(",") if t)}


def chain(NN, PREV, PREVSUM, REF, SUBJ, GROWS, MIN):
    """Смысл параметров задания (SCHOOL р2 № 6): цепочка дней, предмет по правилу смены, опора — мозг на телефоне, рост, бюджет."""
    import json
    import os
    sys.path.insert(0, "kid")
    import subjects
    n = int(NN)
    p = f"gha_out/school_d{n - 1:02d}"
    v2 = f"{p}_v2/summary.json"
    want = v2 if os.path.exists(v2) else f"{p}/summary.json"
    v2job = f"gha_par/school_d{n - 1:02d}_v2.sh"  # SCHOOL р3 № 10: пересчёт прошлого дня задан, но его сводки ещё нет — выбор зависел бы от времени коммита
    m = json.load(open(f"{PREV}/meta.json", encoding="utf-8")) if os.path.exists(f"{PREV}/meta.json") else None
    s = json.load(open(PREVSUM, encoding="utf-8")) if os.path.exists(PREVSUM) else None
    sw = (s or {}).get("switch") or {}
    L = [x.strip() for x in open(PHONE, encoding="utf-8") if x.strip() and not x.startswith("#")]
    src = re.findall(r"^const SRC='([^'\n]*)';", open(PAGE, encoding="utf-8").read(), re.M)  # SCHOOL р3 № 11: ровно одна строка SRC страницы
    job = f"gha_par/school_d{n - 1:02d}.sh"
    yj = open(job, encoding="utf-8").read() if os.path.exists(job) else ""
    y = re.search(r"^export NOAH_SUBJ=(\d+) NOAH_GROWS=(\S+)", yj, re.M)  # строка жизни вчерашнего задания, не комментарий
    try:
        g, yg = grows(GROWS), (grows(y.group(2)) if y else None)
    except ValueError:
        g = yg = None
    c = {f"PREV — конец дня {n - 1} ({p}/state)": PREV == f"{p}/state" and m is not None,
         f"PREVSUM — сводка дня {n - 1} ({want})": PREVSUM == want and s is not None,
         f"пересчёт дня {n - 1} ({v2job}), если задан, уже дал сводку": not os.path.exists(v2job) or os.path.exists(v2),
         "сводка дня — того же мозга: день и урок конца = meta.json PREV": bool(s and m) and (s["end"]["day"], s["end"]["stage"]) == (m["day"], m["stage"]),
         "SUBJ — предмет и смена из сводки прошлого дня (README §8.2)": bool(sw) and SUBJ == str(sw["subject"] + int(bool(sw["switch"]))),
         f"REF — мозг на телефоне ({PHONE})": len(L) >= 2 and REF == L[0],
         f"страница ({PAGE}) читает выгрузку этого мозга (строка const SRC, одна)": len(L) >= 2 and len(src) == 1 and src[0].endswith("/" + L[1])
             and (len(L) < 3 or src[0] == L[2].rstrip("/") + "/" + L[1]),  # арбитр 5, B (S4): репозиторий и ветка — строка 3 phone_brain.txt
         "GROWS — вчерашний рост целиком; новый — только на входе в открытые предметы, при том же предмете — без нового":
             g is not None and yg is not None and SUBJ.isdigit() and all(g.get(k) == v for k, v in yg.items())
             and all(k in [subjects.first_code(j) for j in range(1, int(SUBJ) + 1)] for k in g)
             and (int(SUBJ) != int(y.group(1)) or g == yg),
         "MIN — от 60 до 155 минут": MIN.isdigit() and 60 <= int(MIN) <= 155}
    for k, v in c.items():
        print(f"{'да ' if v else 'НЕТ'} {k}")
    return all(c.values())


def main(argv):
    check = argv[:1] == ["--check"]
    if argv[:1] == ["--chain"]:
        if len(argv) != 8:
            sys.exit(__doc__)
        ok = chain(*argv[1:])
        print("цепочка: " + ("смысл параметров сходится" if ok else "ЕСТЬ РАСХОЖДЕНИЯ"))
        sys.exit(0 if ok else 1)
    args = argv[1:] if check else argv
    if len(args) != 7:
        sys.exit(__doc__)
    NN = args[0]
    s = render(*args)
    out = f"gha_par/school_d{int(NN):02d}.sh"
    if check:
        have = open(out, encoding="utf-8").read().split("\n")
        want = s.split("\n")
        ok = len(have) == len(want) and all(a == b for i, (a, b) in enumerate(zip(have, want)) if i != 2)
        print(f"{out}: {'совпадает с шаблоном (кроме строки 3)' if ok else 'НЕ СОВПАДАЕТ с шаблоном'}")
        sys.exit(0 if ok else 1)
    open(out, "w", encoding="utf-8").write(s)
    print(out)


if __name__ == "__main__":
    main(sys.argv[1:])
