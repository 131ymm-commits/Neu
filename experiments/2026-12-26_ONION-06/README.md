# ONION-06: файлы

- `REPORT.md` — отчёт; числа и рисунок вставляет `report.py` из `report.tmpl.md` и вывода прогонов, `report.py --check` сверяет.
- `PLAN.md` — план до прогона и дополнение к нему; `DEVIATIONS.md` — что добавлено после взгляда на данные.
- `originals/originals.rs` — семь функций клонов дословно и счёт по ним.
- `equal/` — доказательства равенства на AnTT; `equal/broken/` — испорченные нарочно, проверщик обязан отказать.
- `base/`, `libraries/`, `programs/` — база кусков, библиотека из ссылок и программы. Каждый `programs/*.crates` — одна программа как список ссылок.
- `run/` — сценарии внутри контейнера; задания — `gha_cache/onion06_equal.sh`, `onion06_programs.sh`, `rattle_compiler.sh`, вывод — в `gha_out/`.
- `kaggle/build_rattle.py` — запасной путь сборки компилятора; Kaggle 26.12.2026 отвечал «слишком много запросов», сборка идёт на GitHub.
- `floors/` — счёт этажей и удвоений: `floors.py` с `fold.cpp` (задание `gha_par/onion06_floors.sh`), `versions.py` — лишние выпуски пакетов (`onion06_versions.sh`), `halves.py` — удвоения без случайного состава (`onion06_halves.sh`) и без самых крупных пакетов (`onion06_halves_even.sh`), `closed.py` — модель, на которой видно, что мера удвоений негодна, а ровный остаток базы не говорит о фрактале ни за, ни против (`onion06_closed.sh`). Прибор — из `../2026-12-26_ONION-05/bench/`.
