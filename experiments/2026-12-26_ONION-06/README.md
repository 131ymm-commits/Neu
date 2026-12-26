# ONION-06: файлы

- `REPORT.md` — отчёт; числа и рисунок вставляет `report.py` из `report.tmpl.md` и вывода прогонов, `report.py --check` сверяет.
- `PLAN.md` — план до прогона и дополнение к нему; `DEVIATIONS.md` — что добавлено после взгляда на данные.
- `originals/originals.rs` — семь функций клонов дословно и счёт по ним.
- `equal/` — доказательства равенства на AnTT; `equal/broken/` — испорченные нарочно, проверщик обязан отказать.
- `base/`, `libraries/`, `programs/` — база кусков, библиотека из ссылок и программы. Каждый `programs/*.crates` — одна программа как список ссылок для короткого пути. У куска три папки: `src/` — текст, `specs/` — договор, `proofs/` — доказательство; `BUILD.bazel` — ссылки для обычной сборки, `bodies.bzl` — чьё тело у куска `ids`.
- `clones/` — пять функций клонов дословно под договорами базы, `clones/check.py` сверяет дословность с нашей выгрузкой, `clones/source.py` — с исходниками клонов (только на раннере, нужна сеть); `clones_rust/`, `base/ids_broken/`, `base/bytes_broken/` — контроли, их сборка обязана отказать.
- `run/` — сценарии внутри контейнера; задания — `gha_cache/onion06_equal.sh`, `onion06_programs.sh`, `rattle_compiler.sh`, вывод — в `gha_out/`.
- Договоры: `run/contracts.sh` — чистый прогон (задание `gha_cache/onion06_contracts.sh`), его вывод — `gha_out/onion06_contracts/`, вывод первого, с половинным договором у пяти функций, — `gha_out/onion06_contracts_1/`; `run/read_contracts.py` — чтение по правилам плана, `run/test_read_contracts.py` — его крайние случаи, `run/price.py` — цена. Стенд, на котором я искал доказательства, — `gha_cache/onion06_bench.sh`, `run/bench_step.sh`, `run/ask.txt`; его ответы — `gha_out/onion06_bench/`, итогом они не служат. Контроли «падает» и «зависает» — `run/falling.sh`, их проба — `run/falls.sh`; законы сравнения на диалекте Rust — `run/native.sh`.
- `review/contracts-check.md` — замечания независимого проверяющего к разделу 4а и ответы.
- `kaggle/build_rattle.py` — запасной путь сборки компилятора, не понадобился: Kaggle 26.12.2026 отвечал «слишком много запросов», компилятор собран на GitHub.
- `floors/` — счёт этажей и удвоений: `floors.py` с `fold.cpp` (задание `gha_par/onion06_floors.sh`), `versions.py` — лишние выпуски пакетов (`onion06_versions.sh`), `halves.py` — удвоения без случайного состава (`onion06_halves.sh`) и без самых крупных пакетов (`onion06_halves_even.sh`), `closed.py` — модель, на которой видно, что мера удвоений негодна, а ровный остаток базы не говорит о фрактале ни за, ни против (`onion06_closed.sh`). Прибор — из `../2026-12-26_ONION-05/bench/`.
