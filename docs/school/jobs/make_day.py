"""Задание учебного дня школы Ноя из шаблона docs/school/jobs/school_day.sh (запуск — из корня репозитория).

python3 docs/school/jobs/make_day.py NN PREV PREVSUM REF SUBJ GROWS MIN          — пишет gha_par/school_dNN.sh
python3 docs/school/jobs/make_day.py --check NN PREV PREVSUM REF SUBJ GROWS MIN  — сверяет готовое задание с шаблоном

  NN       номер дня;
  PREV     состояние конца прошлого дня (gha_out/school_dMM/state);
  PREVSUM  сводка прошлого дня для правила смены предмета (README §8.2);
  REF      мозг на телефоне — опора ворот (README §8.1);
  SUBJ     число открытых предметов;
  GROWS    рост на входе в предмет (NOAH_GROWS);
  MIN      бюджет жизни в минутах.

Строка 3 шаблона (как заполнять шаблон) заменяется пометкой генератора; --check её не сверяет.
Дни 2 и 3 сделаны той же логикой из черновика сессии (пометка в их строке 3 — «scratchpad make_day.py»);
--check с их параметрами из журнала даёт «совпадает» (16.12.2026).
"""
import re
import sys

T = "docs/school/jobs/school_day.sh"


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


def main(argv):
    check = argv[:1] == ["--check"]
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
