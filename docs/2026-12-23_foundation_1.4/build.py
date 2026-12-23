"""Собирает «Основание» 1.4 из 1.3 по принятым решениям и проверяет правки.

python3 build.py --check                    — проверка всех правок, книгу не трогает
python3 build.py --out ПАПКА                — все решения
python3 build.py --out ПАПКА --bez 4,9      — все, кроме 4 и 9
python3 build.py --out ПАПКА --odin         — ещё и вся книга одним файлом, чтобы читать
python3 build.py --pravki                   — обновить pravki.md («было — стало»)

Папка назначения не может лежать внутри репозитория: до согласия автора книга
собирается только наружу.
"""
import argparse
import glob
import hashlib
import os
import re
import shutil
import sys

ЗДЕСЬ = os.path.dirname(os.path.abspath(__file__))
КОРЕНЬ = os.path.dirname(os.path.dirname(ЗДЕСЬ))
КНИГА = os.path.join(КОРЕНЬ, 'examples/2026-09-24_linguistics_zipf/sources/foundation_1.3/ru')
ЗАМЕР = os.path.join(ЗДЕСЬ, 'A1_SECOND_MEASURE.md')
sys.path.insert(0, ЗДЕСЬ)
sys.dont_write_bytecode = True
from edits import ПРАВКИ, РЕШЕНИЯ  # noqa: E402

# Решение: те, без которых его не внести. 3, 4 и 5 дописаны пунктами к условию из решения 1.
НУЖНО = {3: {1}, 4: {1}, 5: {1}}
ГЛАВЫ = {os.path.basename(f)[:2]: f for f in sorted(glob.glob(КНИГА + '/*.md'))}


def строки(гл):
    with open(ГЛАВЫ[гл], encoding='utf8') as f:
        return f.read().split('\n')


def место(п):
    гл, н = п['место'].split(':')
    return гл, int(н)


def проверка():
    """Каждый старый кусок стоит в своей строке ровно один раз, куски не пересекаются."""
    беда, занято = [], {}
    for i, п in enumerate(ПРАВКИ):
        гл, н = место(п)
        L = строки(гл)
        if п['реш'] not in РЕШЕНИЯ:
            беда.append(f"{п['место']}: решения {п['реш']} нет в списке")
        if not 1 <= н <= len(L):
            беда.append(f"{п['место']}: такой строки нет")
            continue
        s = L[н - 1]
        if п['вид'] == 'вставка':
            if not s.strip():
                беда.append(f"{п['место']}: вставка после пустой строки")
            continue
        k = s.count(п['было'])
        if k != 1:
            беда.append(f"{п['место']}: кусок найден {k} раз: «{п['было'][:70]}»")
            continue
        if п['было'] == п['стало']:
            беда.append(f"{п['место']}: замена ничего не меняет")
        a = s.index(п['было'])
        b = a + len(п['было'])
        for a2, b2, j in занято.get(п['место'], []):
            if a < b2 and a2 < b:
                беда.append(f"{п['место']}: правки {j} и {i} пересекаются")
        занято.setdefault(п['место'], []).append((a, b, i))
    return беда


def лист():
    """Число правок в таблице README совпадает с edits.py."""
    беда = []
    with open(os.path.join(ЗДЕСЬ, 'README.md'), encoding='utf8') as f:
        t = f.read()
    for р in РЕШЕНИЯ:
        if р:
            n = sum(п['реш'] == р for п in ПРАВКИ)
            if not re.search(rf'^\| \*\*{р}\*\* \|.*\| {n} \|$', t, flags=re.M):
                беда.append(f'README: у решения {р} должно стоять {n} правок')
    return беда


def цитаты():
    """«Цитата» (`глава:строка`) в наших текстах стоит в книге дословно; «…» внутри цитаты — пропуск."""
    гладко = lambda t: re.sub(r'\s+', ' ', re.sub(r'[*`]', '', t)).lower()
    беда = []
    for имя in ('README.md', 'zakon.md', 'smeta.md'):
        with open(os.path.join(ЗДЕСЬ, имя), encoding='utf8') as f:
            t = f.read()
        for m in re.finditer(r'«([^«»]+)»[^«»`\n]{0,40}\(`(\d\d):(\d+)`', t):
            строка = гладко(строки(m.group(2))[int(m.group(3)) - 1])
            куски = [гладко(x).strip(' .,;:') for x in m.group(1).split('…') if x.strip()]
            if not all(x in строка for x in куски):
                беда.append(f'{имя}: в {m.group(2)}:{m.group(3)} нет слов «{m.group(1)[:70]}»')
    return беда


def обязанности():
    """Число новых обязанностей в README совпадает со списком в zakon.md, §4."""
    with open(os.path.join(ЗДЕСЬ, 'zakon.md'), encoding='utf8') as f:
        t = f.read().split('## 4. ')[1]
    with open(os.path.join(ЗДЕСЬ, 'README.md'), encoding='utf8') as f:
        л = f.read()
    счёт, р = {}, None
    for s in t.split('\n'):
        m = re.match(r'\*\*Решение (\d+)\.\*\*', s)
        р = int(m.group(1)) if m else р
        if re.match(r'\d+\. ', s):
            счёт[р] = счёт.get(р, 0) + 1
    m = re.search(r'сверх закона — (\d+)\*\*.*?откажитесь от ([\d, и]+)\..*?Обязанностей тогда (\d+)', л)
    if not m or not счёт:
        return ['README: нет строки о числе новых обязанностей']
    долой = [int(x) for x in re.findall(r'\d+', m.group(2))]
    надо = (sum(счёт.values()), sum(k for x, k in счёт.items() if x not in долой))
    есть = (int(m.group(1)), int(m.group(3)))
    return [] if надо == есть else [f'README: обязанностей {есть}, а в списке {надо}']


def мысли_в_листе():
    """Каждая правка решения 17 названа в README по месту: правка мысли не прячется."""
    with open(os.path.join(ЗДЕСЬ, 'README.md'), encoding='utf8') as f:
        л = f.read()
    нет = sorted({п['место'] for п in ПРАВКИ if п['реш'] == 17 and f"`{п['место']}`" not in л})
    return [f'README: решение 17, не названы места {нет}'] if нет else []


def счёт_в_листе():
    f = os.path.join(ЗДЕСЬ, 'README.md')
    with open(f, encoding='utf8') as r:
        t = r.read()
    for р in РЕШЕНИЯ:
        n = sum(п['реш'] == р for п in ПРАВКИ)
        t = re.sub(rf'^(\| \*\*{р}\*\* \|.*\|) \d+ \|$', rf'\g<1> {n} |', t, flags=re.M)
    with open(f, 'w', encoding='utf8') as w:
        w.write(t)


def собрать_главу(гл, решения):
    L = строки(гл)
    замены, вставки = {}, {}
    for п in ПРАВКИ:
        if п['реш'] not in решения or место(п)[0] != гл:
            continue
        (замены if п['вид'] == 'замена' else вставки).setdefault(место(п)[1], []).append(п)
    вых = []
    for н, s in enumerate(L, 1):
        for п in sorted(замены.get(н, []), key=lambda п: -s.index(п['было'])):
            a = L[н - 1].index(п['было'])
            s = s[:a] + п['стало'] + s[a + len(п['было']):]
        вых.append(s)
        пред = None
        for п in вставки.get(н, []):
            if п['сплошь']:
                вых.append(п['стало'])
            else:
                рядом = пред and пред.startswith('- ') and п['стало'].startswith('- ')
                if not рядом:
                    вых.append('')
                вых.extend(п['стало'].split('\n'))
            пред = п['стало']
        if вставки.get(н) and not вставки[н][-1]['сплошь'] and н < len(L) and L[н].strip():
            вых.append('')
    return '\n'.join(вых)


def собрать(папка, решения):
    папка = os.path.abspath(папка)
    if os.path.commonpath([папка, КОРЕНЬ]) == КОРЕНЬ:
        sys.exit('Папка внутри репозитория: до согласия автора книга собирается только наружу.')
    os.makedirs(папка, exist_ok=True)
    for гл, f in ГЛАВЫ.items():
        with open(os.path.join(папка, os.path.basename(f)), 'w', encoding='utf8') as w:
            w.write(собрать_главу(гл, решения))
    if 11 in решения:
        shutil.copy(ЗАМЕР, os.path.join(папка, 'A1_SECOND_MEASURE.md'))
    return папка


def одним_файлом(папка):
    """Вся книга подряд: удобно читать с телефона."""
    куски = []
    for f in sorted(os.listdir(папка), key=lambda f: (f.startswith('A'), f)):
        if re.match(r'(\d\d|A1)_.*\.md$', f):
            with open(os.path.join(папка, f), encoding='utf8') as r:
                куски.append(r.read().strip())
    имя = os.path.join(папка, 'Основание_1.4_черновик.md')
    with open(имя, 'w', encoding='utf8') as w:
        w.write('\n\n---\n\n'.join(куски) + '\n')
    return имя


def правки_md():
    имя = {гл: os.path.basename(f) for гл, f in ГЛАВЫ.items()}
    вых = ['# «Основание» 1.4: что было и что стало',
           '',
           'Файл собран из `edits.py` командой `python3 build.py --pravki`; руками не править. '
           'Число перед правкой — глава и строка русской версии 1.3. Многоточие значит, что строка '
           'показана не вся: остальное в ней не меняется.', '']
    for р, назв in РЕШЕНИЯ.items():
        свои = [п for п in ПРАВКИ if п['реш'] == р]
        свои.sort(key=lambda п: место(п))
        вых += [f'## {р}. {назв}', '', f'Правок: {len(свои)}.', '']
        for п in свои:
            гл, н = место(п)
            s = строки(гл)[н - 1]
            вых.append(f"**{имя[гл][:-3]}, строка {н}** — {п['зачем']}.")
            вых.append('')
            if п['вид'] == 'замена':
                лево = '' if s.startswith(п['было']) else '… '
                право = '' if s.endswith(п['было']) else ' …'
                стало = п['стало'] or '(убрано)'
                вых.append(f"> *Было:* {лево}{п['было']}{право}".replace('> *Было:* > ', '> *Было:* '))
                вых.append('>')
                вых.append(f"> *Стало:* {лево}{стало}{право}".replace('> *Стало:* > ', '> *Стало:* '))
            else:
                вых.append('> *Новое, после этой строки:*')
                вых.append('>')
                вых += ['> ' + t if t else '>' for t in п['стало'].split('\n')]
            вых.append('')
    with open(os.path.join(ЗДЕСЬ, 'pravki.md'), 'w', encoding='utf8') as w:
        w.write('\n'.join(вых))


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--check', action='store_true')
    p.add_argument('--pravki', action='store_true')
    p.add_argument('--out')
    p.add_argument('--odin', action='store_true')
    p.add_argument('--bez', default='', help='номера отвергнутых решений через запятую')
    a = p.parse_args()
    беда = проверка() + ([] if a.pravki else лист()) + цитаты() + обязанности() + мысли_в_листе()
    for б in беда:
        print('ОШИБКА', б)
    if беда:
        sys.exit(1)
    без = {int(x) for x in re.findall(r'\d+', a.bez)}
    решения = set(РЕШЕНИЯ) - без
    сироты = [р for р in sorted(решения) if НУЖНО.get(р, set()) - решения]
    if сироты:
        sys.exit(f'Решения {сироты} дописаны к отвергнутому: уберите и их (--bez) или верните его.')
    print(f'Правок {len(ПРАВКИ)}, решений {len(РЕШЕНИЯ) - 1}; все старые куски на месте, пересечений нет.')
    if a.pravki:
        правки_md()
        счёт_в_листе()
        print('pravki.md и числа в README.md обновлены')
    if a.out:
        папка = собрать(a.out, решения)
        h = hashlib.sha256()
        for f in sorted(f for f in os.listdir(папка) if re.match(r'(\d\d|A1)_', f)):
            with open(os.path.join(папка, f), 'rb') as r:
                h.update(r.read())
        if a.odin:
            print('Одним файлом:', одним_файлом(папка))
        print('Собрано:', папка, 'sha256', h.hexdigest()[:16], '· без решений', sorted(без) or 'нет')


if __name__ == '__main__':
    main()
