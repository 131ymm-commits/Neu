# ONION-06: файлы

- `PLAN.md` — план до прогона.
- `originals/originals.rs` — семь функций клонов дословно и счёт по ним.
- `equal/` — доказательства равенства на AnTT; `equal/broken/` — испорченные нарочно, проверщик обязан отказать.
- `base/`, `libraries/`, `programs/` — база кусков, библиотека из ссылок и программы. Каждый `programs/*.crates` — одна программа как список ссылок.
- `run/` — сценарии внутри контейнера; задания — `gha_cache/onion06_equal.sh`, `onion06_programs.sh`, `rattle_compiler.sh`, вывод — в `gha_out/`.
- `kaggle/build_rattle.py` — запасной путь сборки компилятора; Kaggle 26.12.2026 отвечал «слишком много запросов», сборка идёт на GitHub.
