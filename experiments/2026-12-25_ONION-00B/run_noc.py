#!/usr/bin/env python3
"""ONION-00B, дополнение после данных (DEVIATIONS.md, пункт 9): те же приложения Android без файлов на C и C++. Вызов - как у run_shard.py.
Зачем: слепые читатели нашли, что половина крупнейших «своих» файлов - вложенные библиотеки, а лежат они почти всегда в коде на C и C++. Главное число и ответ правила от этого счёта не зависят.
Счёт тот же (hist.py, run_shard.py), только расширения C и C++ перестают быть кодом."""
import os, runpy, sys
import hist as H
GONE = sorted(e for e, g in H.LANG.items() if g == 'c')
for e in GONE: del H.LANG[e]
if __name__ == '__main__':
    print('кодом не считаются:', ' '.join(GONE)); runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'run_shard.py'), run_name='__main__')
