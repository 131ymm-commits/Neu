#!/usr/bin/env python3
"""ONION-00B, сверка после данных (DEVIATIONS.md, пункт 16): те же программы без предела 2 МБ на файл. Вызов - как у run_shard.py.
Список (nolimit.json) - программы, у которых предел мог что-то изменить: с файлами длиннее 2 МБ (big.py) и отсеянные как «меньше 500 строк», у них такой файл мог быть главным.
Счёт тот же (hist.py, run_shard.py), меняется одно число. Ответ правила замера этим не меняется."""
import os, runpy
import hist as H
H.MAX_BLOB = 10 ** 9
if __name__ == '__main__': runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'run_shard.py'), run_name='__main__')
