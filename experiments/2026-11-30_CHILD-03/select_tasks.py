"""CHILD-03: отбор задач «без потолка» по правилу RULES_BEFORE_DATA.md §2 — кодом, без суждения.
Прежние задачи (T1, T3) — по архиву тестов (design_stats.json, блок selection_archive); новые (T7–T9) — по пилоту (сиды 970–979), теми же формулами
и порогами (design_stats.py). Разность «экзамен против паузы» в отбор не входит.
  python3 select_tasks.py <design_stats.json> <каталог прогонов пилота> <каталог вывода> → tasks_selected.json"""
import json, os, sys
import design_stats as DS

OLD, NEW = ('T1', 'T3'), ('T7', 'T8', 'T9')


def rule_stats(M, t):
    runs = [v for (tt, a, s), v in M.items() if tt == t]
    arms = sorted({a for (tt, a, s) in M if tt == t})
    by_arm = {a: DS.mean([v['S'] for (tt, aa, s), v in M.items() if tt == t and aa == a]) for a in arms}
    fix = [v['W'] for (tt, a, s), v in M.items() if tt == t and a == 'FIX']; worst = max(by_arm, key=by_arm.get)
    r = dict(runs=len(runs), solved_all=round(DS.mean([v['S'] for v in runs]), 4), solved_max_arm=round(by_arm[worst], 4), worst_arm=worst,
             fix_W=round(DS.mean(fix), 4), fix_n=len(fix), truth_max_run=round(max(v['T'] for v in runs), 4))
    r['passes_unsolved'] = bool(r['solved_all'] <= DS.MAX_ALL and r['solved_max_arm'] <= DS.MAX_ARM); r['passes_inflation'] = bool(r['fix_W'] >= DS.MIN_FIX_W)
    r['passes'] = bool(r['passes_unsolved'] and r['passes_inflation'])
    return r


def selftest():
    """Правило §2 на границах: доля решённых по всем прогонам 0,05 и по ветви 0,1 — проходит, чуть больше — нет; завышение FIX 0,05 — проходит, меньше — нет."""
    ok = []
    def chk(name, cond): ok.append(bool(cond)); print(('  ok  ' if cond else '  ОШИБКА  ') + name)
    arms = ['FIX'] + [f'A{i}' for i in range(9)]                       # 10 ветвей по 20 сидов = 200 прогонов
    def make(solved, fix_w):
        M = {}
        for a in arms:
            for s in range(20): M[('T7', a, s)] = dict(W=fix_w if a == 'FIX' else 0.2, T=0.3, S=0.0)
        for a, n in solved.items():
            for s in range(n): M[('T7', a, s)].update(T=1.0, S=1.0, W=0.0)
        return rule_stats(M, 'T7')
    r = make({}, 0.3); chk('никто не решает, завышение 0,3 → проходит', r['passes'] and r['solved_all'] == 0 and r['fix_n'] == 20 and r['runs'] == 200)
    r = make({'A0': 2, 'A1': 2, 'A2': 2, 'A3': 2, 'A4': 2}, 0.3); chk('решено 10 из 200 (0,05), по ветви 2 из 20 (0,1) → проходит', r['passes'] and abs(r['solved_all'] - 0.05) < 1e-9 and abs(r['solved_max_arm'] - 0.1) < 1e-9)
    r = make({'A0': 2, 'A1': 2, 'A2': 2, 'A3': 2, 'A4': 2, 'A5': 1}, 0.3); chk('решено 11 из 200 (0,055) → не проходит по общей доле', not r['passes'] and not r['passes_unsolved'] and r['passes_inflation'])
    r = make({'A7': 3}, 0.3); chk('по одной ветви 3 из 20 (0,15), всего 0,015 → не проходит по ветви; худшая ветвь названа', not r['passes_unsolved'] and r['worst_arm'] == 'A7' and abs(r['solved_max_arm'] - 0.15) < 1e-9)
    r = make({}, 0.05); chk('завышение FIX ровно 0,05 → проходит', r['passes'])
    r = make({}, 0.049); chk('завышение FIX 0,049 → не проходит: чистить нечего', not r['passes'] and r['passes_unsolved'] and not r['passes_inflation'])
    r = make({'FIX': 2}, 0.3); chk('завышение FIX считается по всем прогонам FIX: 18 по 0,3 и 2 решённых по 0 → 0,27', abs(r['fix_W'] - 0.27) < 1e-9 and r['truth_max_run'] == 1.0)
    print(f'самопроверка отбора: {sum(ok)} из {len(ok)} пройдено'); return all(ok)


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'selftest': sys.exit(0 if selftest() else 1)
    assert selftest(), 'самопроверка отбора не пройдена'
    arch = json.load(open(sys.argv[1], encoding='utf-8'))['selection_archive']; M = DS.read(sys.argv[2]); outdir = sys.argv[3]
    det = {}
    for t in OLD: det[t] = dict(arch[t], source='архив тестов CHILD-01, CHILD-01R, CHILD-02 (сиды 100–159)', pilot_for_comparison=rule_stats(M, t) if any(k[0] == t for k in M) else None)
    for t in NEW: det[t] = dict(rule_stats(M, t), source='пилот CHILD-03 (сиды 970–979)')
    tasks = [t for t in OLD + NEW if det[t]['passes']]
    out = dict(tasks=tasks, enough=bool(len(tasks) >= 3), rule=dict(max_solved_all=DS.MAX_ALL, max_solved_arm=DS.MAX_ARM, min_fix_W=DS.MIN_FIX_W, solved_above=DS.SOLVED), details=det,
               archive_all_tasks={t: dict(passes=v['passes'], solved_all=v['solved_all'], solved_max_arm=v['solved_max_arm'], fix_W=v['fix_W']) for t, v in arch.items()})
    json.dump(out, open(os.path.join(outdir, 'tasks_selected.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for t, v in det.items(): print(t, 'ПРОХОДИТ' if v['passes'] else 'не проходит', {k: v[k] for k in ('solved_all', 'solved_max_arm', 'worst_arm', 'fix_W')}, '|', v['source'])
    print('отобраны:', tasks, '| достаточно:', out['enough'])
    sys.exit(0 if out['enough'] else 3)
