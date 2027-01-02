"""WEIGHTS-01: таблица пилота из gha_out/weights01_pilot/wdiary.json (только чтение json; описательно, пост-хок)."""
import json, sys
d = json.load(open(sys.argv[1] if len(sys.argv) > 1 else 'gha_out/weights01_pilot/wdiary.json'))
ch = d['chain']; f = lambda x: f'{x:.3f}' if isinstance(x, float) else str(x)
print('пара | кто | М1 всё | М1 нейр 0-89 q50 | М2 S/всё | М3 n top10 (гаусс) | М3 n эфф.ранг (гаусс) | М3ф | М4 знак (перем.) | М6 ρ(F,|Δ|) S_F | М8 ρ≥0,9 тожд CKA (необуч.)')
for p in d['pairs']:
    a, b = ch[p['a']]['path'].split('/')[1], ch[p['b']]['path'].split('/')[1]
    for w in ('kid', 'twin'):
        m = p[w]; n3 = m['m3']['n']; m8 = m['m8']
        print(' | '.join([f'{a}→{b}', w, f(m['m1']['all_raw']), f(m['m1']['neuron_rel']['0-89']['q50']),
              f"{f(m['m2']['share_S'])}/{f(m['m2']['share_all'])}", f"{f(n3['delta']['top10'])} ({f(n3['gauss']['top10'])})",
              f"{n3['delta']['eff_rank']:.1f} ({n3['gauss']['eff_rank']:.1f})", str(m['m3f']['func_rank']),
              f"{f(m['m4']['pred']['agree'])} ({f(m['m4']['shuffled']['agree'])})",
              f"{f(m['m6']['probe_F']['spearman_F_absD'])} {f(m['m6']['probe_F']['S_F'])}",
              f"{f(m8['next']['frac_rho_ge_0.9'])} {f(m8['next']['ident'])} {f(m8['next']['cka_common'])} ({f(m8['untrained']['cka_common'])})"]))
print('\nМ5 косинус соседних суточных сдвигов (всё, сырые): ' + '; '.join(f"{t['a']}: малыш {f(t['kid']['all_raw'])}, близнец {f(t['twin']['all_raw'])}" for t in d['triples']))
print('\nМ9/М10 малыш ↔ близнец в один день: ' + '; '.join(f"{ch[s['i']]['path'].split('/')[1]}: тожд 0-89 {f(s['m9']['ident_by_block']['0-89'])}, ответы {f(s['m9']['answers_agree'])}, CKA {f(s['m9']['cka'])} (необуч. {f(s['m9']['untrained']['cka'])}), М10 {f(s['m10']['aligned_fixed'])} (сырое {f(s['m10']['raw'])})" for s in d['same_day']))
print('\nМ7 ‖U_n‖ малыш / близнец: ' + '; '.join(f"{ch[i]['path'].split('/')[1]} {n['kid']['all']['Un']:.1f}/{n['twin']['all']['Un']:.1f}" for i, n in enumerate(d['norms'])))
