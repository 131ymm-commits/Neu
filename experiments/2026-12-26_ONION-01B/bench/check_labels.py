"""Полны ли метки: у каждой записи списка есть код из списка дел. Печатает только ошибки разметки, ничего не считает.
Запуск: python3 check_labels.py СПИСОК.txt МЕТКИ.json"""
import json, os, re, sys

JOBS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'jobs.json'))); JOB, CARE = set(JOBS['дела']), set(JOBS['уход'])


def ids(text): return re.findall(r'^=== ([FC]\d+) \|', text, re.M)


def code(x): return 'other' if isinstance(x, str) and x.split(':')[0].strip() == 'other' else x


def wrong(need, got):
    """Список ошибок. Функция: код. Перемена: список от одной до трёх записей {code, need, share}, доли в сумме 100."""
    out = [f'missing {i}' for i in need if i not in got] + [f'unknown entry {i}' for i in got if i not in need]
    for i, v in got.items():
        if i[0] == 'F':
            if code(v) not in JOB | {'other'}: out.append(f'{i}: unknown code {v!r}')
            continue
        if not isinstance(v, list) or not 1 <= len(v) <= 3: out.append(f'{i}: must be a list of one to three needs'); continue
        for x in v:
            if not isinstance(x, dict) or set(x) != {'code', 'need', 'share'}: out.append(f'{i}: each need has code, need, share'); break
            if code(x['code']) not in JOB | CARE | {'other'}: out.append(f'{i}: unknown code {x["code"]!r}')
            if not str(x['need']).strip() or len(str(x['need']).split()) > 14: out.append(f'{i}: the need must have 1 to 12 words')
        else:
            if abs(sum(float(x['share']) for x in v) - 100) > 1: out.append(f'{i}: shares must add up to 100')
    return out


if __name__ == '__main__':
    need = ids(open(sys.argv[1], encoding='utf-8').read())
    try: bad = wrong(need, json.load(open(sys.argv[2], encoding='utf-8')))
    except (OSError, ValueError) as e: bad = [f'cannot read the labels: {e}']
    print('\n'.join(bad[:60]) or f'OK: {len(need)} entries'); sys.exit(bool(bad))
