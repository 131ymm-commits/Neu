"""Общий счётчик трат ONION-01: сколько уже потрачено всеми заданиями и влезает ли следующее. Запуск: python3 total.py ПРЕДЕЛ_ЭТОГО_ЗАДАНИЯ [--root gha_out] - код 1, если вместе вышло бы больше 12 долларов.
Счётчик одного задания (purse.py) чужих трат не видит. Задание, чьи результаты потеряны, считается истраченным на весь предел: bench/lost.json {"имя": доллары}. Сухие прогоны (onion01_dry*) не в счёт: там денег нет."""
import argparse, glob, json, os, sys

STOP = 12.0      # остановка автора - 15 евро; остаток - на курс и налог
HERE = os.path.dirname(os.path.abspath(__file__))


def spent(root, lost):
    out = {}
    for p in sorted(glob.glob(f'{root}/onion01_*/**/purse.json', recursive=True)):
        job = os.path.relpath(p, root).split(os.sep)[0]
        if not job.startswith('onion01_dry'): j = json.load(open(p)); out[job] = out.get(job, 0.0) + max(j['потрачено'], sum(r['цена'] for r in j['строки']))
    for job, usd in lost.items(): out[job] = max(out.get(job, 0.0), float(usd))
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('limit', type=float); ap.add_argument('--root', default='gha_out'); a = ap.parse_args()
    f = HERE + '/lost.json'; x = spent(a.root, json.load(open(f)) if os.path.exists(f) else {}); t = sum(x.values()); ok = t + a.limit <= STOP + 1e-9
    print('потрачено прежде', {k: round(v, 4) for k, v in x.items()}, 'всего', round(t, 4), 'предел этого задания', a.limit, 'остановка', STOP, 'влезает' if ok else 'НЕ ВЛЕЗАЕТ'); sys.exit(0 if ok else 1)


if __name__ == '__main__': main()
