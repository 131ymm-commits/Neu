"""Дословны ли тексты клонов: из clones/src/text.rt убираются пояснения и строки договоров, остальное сверяется
с originals/originals.rs знак в знак, кроме пробелов. Запуск из папки опыта: python3 -B clones/check.py"""
import re, sys

def functions(path):
    text = re.sub(r'^\s*//.*$', '', open(path, encoding='utf-8').read(), flags=re.M)
    text, contracts = re.subn(r'^\s*ensures \{.*\}\s*$', '', text, flags=re.M)
    found = {}
    for module in re.finditer(r'^(?:pub )?mod (\w+) \{\n(.*?)^\}', text, flags=re.M | re.S):
        found[module[1]] = re.sub(r'\s+', '', module[2])
    return found, contracts

ours, contracts = functions('clones/src/text.rt')
theirs, _ = functions('originals/originals.rs')
bad = [name for name in ours if ours[name] != theirs.get(name)]
print(f"функций {len(ours)}, строк договора {contracts}, не дословно: {bad or 'нет'}")
sys.exit(bool(bad) or len(ours) != 5 or contracts != 5)
