"""Общий счётчик трат второго шага: сколько уже потрачено заданиями onion01b_* и влезает ли это. Запуск: python3 spent.py ИМЯ_ЗАДАНИЯ ПРЕДЕЛ [--root gha_out] - код 1, если вместе вышло бы больше остановки или задание свой предел не записало.
Остановка автора - 4 евро («Начинай, до 4 евро»); 3,2 доллара - с запасом на курс и налог. Сухие прогоны (onion01b_dry*) не в счёт: там денег нет.
Каждое платное задание записывает свой предел в reserved.json {"имя": доллары} тем же коммитом, каким ставится. Пока его кошелёк не вернулся в ветку (задание идёт, упало или вывод потерян), истраченным считается весь предел; вернулся - настоящая трата.
Поэтому два задания под разными именами, поставленные одновременно, вместе за остановку не выйдут."""
import argparse, glob, json, os, sys

STOP = 3.2; HERE = os.path.dirname(os.path.abspath(__file__)); BOOK = HERE + '/reserved.json'


def purses(root):
    out = {}
    for p in sorted(glob.glob(f'{root}/onion01b_*/**/purse.json', recursive=True)):
        job = os.path.relpath(p, root).split(os.sep)[0]
        if not job.startswith('onion01b_dry'): j = json.load(open(p)); out[job] = out.get(job, 0.0) + max(j['потрачено'], sum(r['цена'] for r in j['строки']))
    return out


def allowed(job, limit, paid, book):
    """(можно ли, словами). paid - настоящие траты по заданиям, book - записанные пределы."""
    if job in paid: return False, 'имя занято: у задания уже есть траты'
    if abs(float(book.get(job, -1)) - limit) > 1e-9: return False, f'предел {limit} не записан за {job} в reserved.json: {book}'
    total = sum(paid.get(j, float(book.get(j, 0))) for j in {*paid, *book}); return total <= STOP + 1e-9, f'потрачено {({k: round(v, 4) for k, v in paid.items()})}, записано {book}, всего с этим заданием до {round(total, 4)} при остановке {STOP}'


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('job'); ap.add_argument('limit', type=float); ap.add_argument('--root', default='gha_out'); a = ap.parse_args()
    ok, why = allowed(a.job, a.limit, purses(a.root), json.load(open(BOOK)) if os.path.exists(BOOK) else {}); print('деньги:', why, '-', 'влезает' if ok else 'НЕЛЬЗЯ'); sys.exit(0 if ok else 1)


if __name__ == '__main__': main()
