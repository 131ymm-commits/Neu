"""Есть ли тексты пяти функций в исходниках клонов на тех же снимках, по которым шёл счёт ONION-05. Нужна сеть, поэтому
запускается только на раннере, из папки опыта: python3 -B clones/source.py. Сравнение — знак в знак, кроме пробелов.
Печатает адрес, снимок и что стояло перед «fn»: наша выгрузка режет текст с этого слова."""
import json, re, sys, urllib.request
from pathlib import Path

commits = json.loads(Path("../../gha_out/onion05_count/count.json").read_text(encoding="utf-8"))["снимки"]
wrong = 0
for path in ("clones/src/names.rt", "clones/src/numbers.rt"):
    text = Path(path).read_text(encoding="utf-8")
    for where, function in re.findall(r"^    // (\S+:\S+)\n(.*?^    \})$", text, flags=re.M | re.S):
        function = re.sub(r"^\s*ensures \{.*\}\s*$", "", function, flags=re.M)
        repo, file = where.split(":")
        url = f"https://raw.githubusercontent.com/storytold/{repo}/{commits[repo]}/{file}"
        with urllib.request.urlopen(url, timeout=60) as answer:
            source = answer.read().decode("utf-8")
        ours = re.sub(r"\s+", "", function.replace("pub fn", "fn", 1))
        starts = [m.start() for m in re.finditer(r"\bfn\b", source)]
        same = [i for i in starts if re.sub(r"\s+", "", source[i:i + 4 * len(function)]).startswith(ours)]
        before = [source[source.rfind("\n", 0, i) + 1:i].strip() or "ничего" for i in same]
        print(f"{where} на {commits[repo][:8]}: {'дословно' if same else 'НЕ НАЙДЕНО'}, перед «fn» — {', '.join(before) or '—'}")
        wrong += not same
sys.exit(wrong)
