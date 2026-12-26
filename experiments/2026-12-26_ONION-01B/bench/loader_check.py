"""ONION-01B, шаг 2: хватает ли слов просьбы. В ней сказано «как читает SafeLoader»; эталон читает той же библиотекой на C. Случаи, где два чтения дают разный ответ, моделью не выводятся из правила - печатаются поимённо.
Запуск на раннере: python3 loader_check.py НАБОРЫ_ВЕТВЕЙ ВЫХОД.json"""
import base64, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, '../../2026-12-25_ONION-01/bench')]
import box as B, judge as J      # noqa: E402


def differ(cases, res):
    """Случаи, где ответ без библиотеки на C не тот, что записан."""
    by = {r['id']: r for r in res}; return [c for c in cases if (by[c['id']]['out'], by[c['id']]['code'], by[c['id']]['timeout']) != (c['stdout'], c['code'], False)]


def main(sets, out, box=None):
    box = box or B.Docker(); text = lambda x: base64.b64decode(x or '').decode('utf-8', 'replace')[:300]; rep = {}
    for b, image in (('rule', 'one'), ('exact', 'one')):
        for p in ('shyaml', 'cfn-flip', 'remarshal', 'yamale'):
            s = J.load_set(f'{sets}/{b}/sets/{p}.json.xz'); cases = s['открытые'] + s['закрытые']; opened = {c['id'] for c in s['открытые']}
            res = box.cases(image, None, {'cmd': [p], 'env': {'PYTHONHASHSEED': '0', 'ONE_LOADER': 'py', **({'ONE_RULES': ''} if b == 'exact' else {})}, 'procs': 4, 'timeout': 20, 'cases': [J.bare(c) for c in cases]}, timeout=1800); bad = differ(cases, res); by = {r['id']: r for r in res}
            rep[f'{b} {p}'] = [{'id': c['id'], 'открытый': c['id'] in opened, 'kind': c['kind'], 'args': c['args'], 'вход': text(c['stdin']) or {k: text(v) for k, v in c['files'].items()}, 'ждали': [text(c['stdout']), c['code']], 'вышло': [text(by[c['id']]['out']), by[c['id']]['code']]} for c in bad]; print(b, p, 'случаев', len(cases), 'зависит от библиотеки на C', len(bad), [(c['id'], c['kind']) for c in bad][:12], flush=True)
    json.dump(rep, open(out, 'w'), ensure_ascii=False, indent=1)


if __name__ == '__main__': main(*sys.argv[1:])
