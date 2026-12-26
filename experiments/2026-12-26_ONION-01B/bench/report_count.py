"""ONION-01B, шаг 1: числа отчёта - из файлов счёта в шаблон report-count.tmpl.md. Запуск: python3 report_count.py. Имя в фигурных скобках без значения - ошибка."""
import json, lzma, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__)); HOME = os.path.dirname(HERE); sys.path.insert(0, HERE)
import count as C, needs as N, saving as S, texts as T     # noqa: E402
sys.path.insert(0, os.path.join(HERE, '../../../tools')); import support_bits as W     # noqa: E402
load = lambda f: json.load(open(f'{HOME}/labels/{f}')); HIST = os.path.join(HERE, '../../../gha_out/onion01b_hist/hist'); mean = lambda v: sum(v) / len(v)
ru = lambda x, d=1: f'{x:.{d}f}'.replace('.', ','); big = lambda x: f'{round(x):,}'.replace(',', ' ')
def span(v, d=1, k=1): a, b = sorted((ru(k * v[0], d), ru(k * v[1], d)), key=lambda s: float(s.replace(',', '.'))); return a if a == b else f'{a}–{b}'


def values():
    c, n, s, h = load('count.json'), load('needs-count.json'), load('strict-count.json'), load('strict-read.json'); V = {}; R = 'AB'; ix = load('changes-index.json'); save = load('saving.json'); trace = json.loads(lzma.open(os.path.join(HERE, '../../../gha_out/onion01b_trace/trace.json.xz')).read())['исходные']
    for name, b in c['тела'].items():
        q = [b['читатели'][r] for r in R]; k = name.replace('-', '_'); total = b['строк в функциях']
        V.update({f'{k}_строк': big(total), f'{k}_м1': ru(100 * b['есть сейчас, мера 1']), f'{k}_стр': ru(100 * b['есть сейчас, по строкам']['доля']), f'{k}_каппа': ru(b['читатели между собой']['каппа'], 2)})
        for kind in ('строго', 'щедро'): V[f'{k}_потолок_{kind}'] = span([x[kind]['потолок библиотеки'] for x in q], k=100)
        V[f'{k}_исчезнет'] = span([x['строго']['исчезнет, доля тела'] for x in q], k=100); V[f'{k}_исчезнет_без_args'] = span([(x['строго']['исчезнет, строк'] - x['строго']['исчезнет по делам'].get('args', 0)) / total for x in q], k=100)
    bodies = [b for b in c['тела'].values()]; every = lambda f: [f(b['читатели'][r], b) for b in bodies for r in R]
    V['тела_потолок'] = span([min(z := every(lambda x, b: x['строго']['потолок библиотеки'])), max(z)], k=100); V['тела_исчезнет'] = span([min(z := every(lambda x, b: x['строго']['исчезнет, доля тела'])), max(z)], 0, 100)
    V['тела_исчезнет_без_args'] = span([min(z := every(lambda x, b: (x['строго']['исчезнет, строк'] - x['строго']['исчезнет по делам'].get('args', 0)) / b['строк в функциях'])), max(z)], 0, 100); V['каппа_функций'] = span([min(z := [b['читатели между собой']['каппа'] for b in [*bodies, *c['исходные'].values()]]), max(z)], 2)
    q = [(b['читатели'][x]['строго'], sum(len(T.filled(t.split('\n'))) for t in T.bodies()[m][2].values()), b['строк в функциях'], m) for m, b in c['тела'].items() for x in R]; V['всего_исчезнет'] = span([min(z := [x['исчезнет, строк'] / n for x, n, _, _ in q]), max(z)], 0, 100); V['вне_функций'] = span([min(z := [1 - f / n for _, n, f, _ in q]), max(z)], 0, 100)
    V['args_середина'] = ru(100 * mean([x['исчезнет по делам'].get('args', 0) / x['исчезнет, строк'] for x, *_ in q]), 0); V['достижимо'] = ru(100 * mean([(x['потолок библиотеки'] - x['исчезнет, доля библиотеки']) / (1 - x['исчезнет, доля библиотеки']) for x, _, _, m in q if m.startswith('haiku-yaml')]), 0)
    V['щедро_выше'] = span([min(z := [100 * (b['читатели'][x]['щедро']['потолок библиотеки'] - b['читатели'][x]['строго']['потолок библиотеки']) for b in bodies for x in R]), max(z)], 0)
    r = c['правило']; V.update({'правило_потолок': ru(100 * r['потолок']), 'правило_сейчас': ru(100 * r['есть сейчас']), 'правило_разница': ru(r['разница, пунктов']), 'потолок_три_тела': ru(100 * mean([b['читатели'][x]['строго']['потолок библиотеки'] for m, b in c['тела'].items() if m.startswith('haiku-yaml') for x in R]))})
    for g, k in (('yaml', 'у'), ('разные', 'р')):
        o = c['исходные'][g]; q = [o['читатели'][x] for x in R]; total = o['строк в функциях']; l = o['библиотеки']
        V.update({f'{k}_строк_функций': big(total), f'{k}_общих': span([x['строго']['строк с общим делом'] for x in q], 0, 100), f'{k}_общих_щедро': span([x['щедро']['строк с общим делом'] for x in q], 0, 100), f'{k}_исчезнет': span([x['строго']['исчезнет, доля'] for x in q], 0, 100), f'{k}_исчезнет_щедро': span([x['щедро']['исчезнет, доля'] for x in q], 0, 100), f'{k}_каппа': ru(o['читатели между собой']['каппа'], 2),
                  f'{k}_исчезнет_без_args': span([(x['строго']['исчезнет, строк'] - x['строго']['исчезнет по делам'].get('args', 0)) / total for x in q], 0, 100), f'{k}_библиотек_общих': big(two := sum(x['работают на две и больше'] for x in l.values())), f'{k}_библиотек': big(sum(x['строк'] for x in l.values())), f'{k}_библиотек_раз': ru(two / total)})
        V[f'{k}_своих'] = big(sum(len(ls) for p in T.JOBS['кому нужно'][g]['программы'] for rows in trace[p]['функции'].values() for *_, ls in rows))
        if q[0]['правда по файлу']: V[f'{k}_правда'] = span([x['правда по файлу']['верно'] for x in q], 0, 100)
        w = n[g]; a = [w[x] for x in R]; m = {'yaml': 'yaml', 'разные': 'mixed'}[g]; z = [s[f'{x}-{m}'] for x in R]; y = h[g]; lines, size = y['строк перемен'], y['размер исходных']
        V.update({f'{k}_перемен_строк': big(lines), f'{k}_перемен_раз': ru(lines / size), f'{k}_размер': big(size), f'{k}_широко': span([x['широко, таблица строго']['доля'] for x in a], 0, 100), f'{k}_широко_раз': span([x['широко, таблица строго']['в размерах'] for x in a], 2), f'{k}_широко_щедро_раз': span([x['широко, таблица щедро']['в размерах'] for x in a], 2),
                  f'{k}_широко_без_args_раз': span([x['широко, таблица строго']['без args, в размерах'] for x in a], 2), f'{k}_уход': span([x['уход, доля'] for x in a], 0, 100), f'{k}_каппа_перемен': ru(w['читатели между собой']['каппа'], 2),
                  f'{k}_строго': span([x['низ']['доля'] for x in z], 0, 100), f'{k}_строго_раз': span([x['низ']['в размерах'] for x in z], 2), f'{k}_строго_верх_раз': span([x['верх']['в размерах'] for x in z], 2), f'{k}_моё_раз': span([min(v[e] for x in R for v in (y[x], y[x]['с долями проверяющего']) for e in ('низ', 'верх')) / size, max(v[e] for x in R for v in (y[x], y[x]['с долями проверяющего']) for e in ('низ', 'верх')) / size], 2), f'{k}_обе_раз': ru(y['обе цепочки'] / size, 2),
                  f'{k}_сбер': span([min(save[g][x]['сбережено, низ'] for x in R), max(save[g][x]['сбережено, верх'] for x in R)], 2), f'{k}_нужно': span(save[g]['нужно']['сбережено'], 2),
                  f'{k}_прочитано': span([y[x]['прочитано'] / y[x]['принято'] for x in R], 0, 100), f'{k}_групп': ' и '.join(f'{x["устояло групп"]} из {x["групп"]}' for x in z)})
    V['обманок'] = f'{sum(x["обманок устояло"] for x in s.values())} из {sum(x["обманок"] for x in s.values())}'; V['чужих'] = f'{sum(x["чужих устояло"] for x in s.values())} из {sum(x["чужих нужд в группах"] for x in s.values())}'
    V['сбер_доля'] = span([min(z := [v for g in ('yaml', 'разные') for x in R for v in save[g][x]['доля объёма']]), max(z)], 0, 100); n = [len({ix[x.split('.')[0]][1] for x in q}) for m in ('yaml', 'mixed') for x_ in R for q in S.needs(f'{x_}-{m}')]; V['групп_из_двух'], V['групп_принято'] = n.count(2), len(n); V['спорных'], V['спорных_прочитано'] = save['спорных'], save['спорных прочитано']
    x = load('extra.json'); V['достижимо_всё'] = span([x['докуда дойти']['и из файлов команд ' + r] for r in R], 0, 100); V['у_библиотек_остаток'] = big(x['библиотеки']['остаток']); V['большая_доля'] = ru(100 * x['группы']['доля большей программы, средняя'], 0); assert abs(100 * mean([x['докуда дойти']['в библиотеке ' + r] for r in R]) - float(V['достижимо'].replace(',', '.'))) < 0.5 and (x['группы']['групп'], x['группы']['из двух программ']) == (V['групп_принято'], V['групп_из_двух']) and not x['библиотеки']['не загрузились'], 'extra.json посчитан по другим меткам'
    for k, g in (('у', 'yaml'), ('р', 'разные')): V[f'{k}_порог_низ'], V[f'{k}_порог_верх'] = (ru(e, 2) for e in x['порог'][g]['края 90 %'])
    w = [h[g][r] for g in ('yaml', 'разные') for r in R]; V['подтверждено'] = span([min(z := [y['подтверждено'] / y['прочитано'] for y in w]), max(z)], 0, 100); V['моих_вердиктов'] = sum(len(v) for v in load('verify/by-hand.json')['вердикты'].values()); V['моё_верх_проверяющего'] = ' и '.join(ru(max((h[g][r]['подтверждено'] + h[g][r]['остаток'] / 4) / h[g]['размер исходных'] for r in R), 2) for g in ('yaml', 'разные'))
    key, real = load('groups/key.json'), load('verify/key.json'); names = [f'{x}-{m}' for x in R for m in ('yaml', 'mixed')]; nose = [N.nose([x['members'] for x in load(f'groups/{m}.json')], key[m]) for m in names]; assert sum(x['найдено'] for x in nose) == sum(x['пересказов'] for x in nose) == sum(x['чужих'] for x in nose) == 20; V['чужих_в_группах'] = sum(x['чужих в группах'] for x in nose)
    own = lambda m, i: ix[key[m][i][0].replace('чужая ', '').split('.')[0]][1]; alive = [(len(g), len({own(m, i) for i in load(f'verify/{m}.json')[q]['holds']}) >= 2) for m in names for q, (kind, g) in real[m].items() if kind == 'группа']; V['пар_устояло'] = f'{sum(ok for n, ok in alive if n == 2)} из {sum(n == 2 for n, _ in alive)}'; V['групп_устояло'] = f'{sum(ok for n, ok in alive if n > 2)} из {sum(n > 2 for n, _ in alive)}'; assert all(len(g) == 2 for m in names for kind, g in real[m].values() if kind == 'обманка')
    TF = T.JOBS['правда по файлу']; rows = [(x['строк'], TF.get(f'{x["файл"]}:{x["имя"]}') or TF.get(x['файл'])) for x in T.functions({k: x for p in T.JOBS['кому нужно']['yaml']['программы'] for k, x in T.original(p).items()})]; V['правда_строк'] = sum(n for n, t in rows if t); V['правда_общих'] = sum(n for n, t in rows if t in C.shared('yaml', 'строго')); V['вес'] = ru(W.track_update()['наш_разведка', 'полный текст']['bits'])
    b = load('verify/blind-sample.json'); yes = [x for x in b if x['проверяющий'] == 'да']; no = [x for x in b if x['проверяющий'] == 'нет']; V.update({'слепо_принято': len(yes), 'слепо_да': sum(x['я'] == 'да' for x in yes), 'слепо_сомнение': sum(x['я'] == 'сомнение' for x in yes), 'слепо_отклонено': len(no), 'слепо_отклонено_да': sum(x['я'] == 'да' for x in no), 'слепо_отклонено_сомнение': sum(x['я'] == 'сомнение' for x in no)})
    own = [[x['когда'] for x in items if ix[x['id']][1] == p] for items in T.changes(HIST).values() for p in sorted({ix[x['id']][1] for x in items})]; month = lambda t: int(t[:4]) + int(t[5:7]) / 12; t = sorted(month(max(v)) - month(min(v)) for v in own)
    V.update({'программ': len(own), 'лет_от': ru(t[0], 0), 'лет_до': ru(t[-1], 0), 'лет_середина': ru(mean(t[len(t) // 2 - 1:len(t) // 2 + 1]), 0), 'перемен_всего': big(sum(map(len, own)))})
    return V


def main():
    V = values(); json.dump(V, open(f'{HOME}/labels/report-numbers.json', 'w'), ensure_ascii=False, indent=1); text = open(f'{HOME}/report-count.tmpl.md').read(); lost = sorted({m for m in re.findall(r'\{(\w+)\}', text) if m not in V})
    if lost: sys.exit(f'нет значений: {lost}')
    used = {k: V[k] for k in sorted(set(re.findall(r'\{(\w+)\}', text)))}; os.makedirs(f'{HOME}/labels/report', exist_ok=True)      # для ledger.py audit: числа, которые вставлены программой; остальные написаны руками, и сверка их покажет
    json.dump({k: [float(x.replace(' ', '').replace(',', '.')) for x in re.findall(r'\d[\d ]*(?:,\d+)?', str(v))] for k, v in used.items()}, open(f'{HOME}/labels/report/used.json', 'w'), ensure_ascii=False, indent=1)
    open(f'{HOME}/REPORT-COUNT.md', 'w').write(re.sub(r'\{(\w+)\}', lambda m: str(V[m[1]]), text)); print('вставлено', len(re.findall(r'\{\w+\}', text)), 'чисел')


if __name__ == '__main__':
    if len(sys.argv) > 1: print('\n'.join(f'{k} = {v}' for k, v in values().items()))
    else: main()
