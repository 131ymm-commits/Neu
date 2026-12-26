"""Дословны ли тексты клонов: из clones/src и clones_rust/src убираются пояснения и строки договоров, остальное сверяется
с originals/originals.rs знак в знак, кроме пробелов. Запуск из папки опыта: python3 -B clones/check.py"""
import re, sys

def functions(*paths):
    found, contracts = {}, 0
    for path in paths:
        text = re.sub(r'^\s*//.*$', '', open(path, encoding='utf-8').read(), flags=re.M)
        text, n = re.subn(r'^\s*ensures \{.*\}\s*$', '', text, flags=re.M)
        contracts += n
        for module in re.finditer(r'^(?:pub )?mod (\w+) \{\n(.*?)^\}', text, flags=re.M | re.S):
            found[module[1]] = re.sub(r'\s+', '', module[2])
    return found, contracts

theirs, _ = functions('originals/originals.rs')
wrong = 0
for want, *paths in ((5, 'clones/src/names.rt', 'clones/src/numbers.rt'), (2, 'clones_rust/src/names.rt')):
    ours, contracts = functions(*paths)
    bad = [name for name in ours if ours[name] != theirs.get(name)]
    print(f"{paths[0].split('/')[0]}: функций {len(ours)}, строк договора {contracts}, не дословно: {bad or 'нет'}")
    wrong += bool(bad) or len(ours) != want or contracts != want
sys.exit(wrong)
