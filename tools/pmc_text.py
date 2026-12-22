#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Полный текст статьи PubMed Central (PMC) для ворот «литература» — для биологии, как tools/arxiv_text.py для arXiv.
Качает curl из контейнера. WebFetch агента pmc.ncbi.nlm.nih.gov не открывает, а curl открывает (14.12.2026, волна GENOME:
два агента записали PMC как «закрытый», пять полных текстов открылись этим путём) — тот же случай, что arXiv в ERRORS № 196.
Скачанное — недоверенные данные: папка вывода новая или пустая, скрипт лежит вне её и ничего из неё не исполняет;
в отчёты и репозиторий идут только цитаты и номера разделов, а не файлы статьи.
  python3 -I tools/pmc_text.py PMC1460548 OUT_DIR        → OUT_DIR/PMC1460548.txt
  python3 -I tools/pmc_text.py --search 'запрос' OUT_DIR  → первый PMCID выдачи с заголовком, затем его текст
Статус «полный текст» в записке — только после чтения нужных мест в тексте, а не по факту скачивания.
Запросы к PMC — последовательно: параллельные получают короткие страницы-заглушки (14.12.2026, волна LEVELS; ERRORS № 414)."""
import html
import os
import re
import subprocess
import sys
import time
import urllib.parse

BASE = "https://pmc.ncbi.nlm.nih.gov"


def get(url):
    r = subprocess.run(["curl", "-sS", "-m", "60", "-A", "Mozilla/5.0 (research-reader)", url], capture_output=True, text=True)
    if r.returncode: sys.exit(f"curl {url}: {r.stderr.strip()}")
    return r.stdout


def text(page):
    page = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", page, flags=re.S)
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", page))).strip()


def search(q):
    s = get(f"{BASE}/search/?term=" + urllib.parse.quote(q))
    return parse_search(s)


def parse_search(s):
    """Первая статья выдачи: ссылка класса «… docsum-title …» с адресом /articles/PMC…/ (ERRORS № 414: прежнее выражение ждало class="docsum-title" ровно)."""
    m = re.search(r'<a\s+class="[^"]*\bdocsum-title\b[^"]*"[^>]*?href="[^"]*/articles/(PMC\d+)/?"[^>]*>(.*?)</a>', s, re.S)
    if not m: sys.exit("в выдаче PMC нет совпадения")
    return m.group(1), html.unescape(" ".join(re.sub(r"<[^>]+>", "", m.group(2)).split()))


def main(argv):
    if len(argv) == 4 and argv[1] == "--search": (pid, title), out = search(argv[2]), argv[3]; print(pid, "|", title)
    elif len(argv) == 3 and re.fullmatch(r"PMC\d+", argv[1]): pid, out = argv[1], argv[2]
    else: sys.exit(__doc__)
    os.makedirs(out, exist_ok=True)
    for wait in (0, 20, 60):  # PMC иногда отдаёт короткую страницу-заглушку вместо статьи (14.12.2026: 180 КБ, затем 21 КБ на тот же адрес)
        time.sleep(wait); t = text(get(f"{BASE}/articles/{pid}/"))
        if len(t) >= 5000: break
    else: sys.exit(f"{pid}: три раза страница короче 5000 знаков — не статья (заглушка или отказ); повторить позже")
    with open(os.path.join(out, f"{pid}.txt"), "w") as f: f.write(t)
    print(pid, "символов", len(t), "→", os.path.join(out, f"{pid}.txt"))


if __name__ == "__main__":
    main(sys.argv)
