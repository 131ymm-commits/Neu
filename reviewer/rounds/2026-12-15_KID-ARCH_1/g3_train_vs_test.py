"""KID-ARCH р1, пост-хок: у G3 SOCIAL-3 разрыв старого и свежего мозга — в обучаемости (train_acc на потоке уроков) или в обобщении
(new_in — мерный набор длин 1–7)? train_acc — средняя точность на обучающих пачках за последние SOC_EVERY шагов перед точкой
(kid/partner.py). Парный t по сидам 0–11 (t 0,975 при 11 ст. св. = 2,200985). Читаются файлы сидов после итогов и отчёта SOCIAL-3."""
import glob, json, math, os, re
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'gha_out')
F = {}
for g in glob.glob(os.path.join(ROOT, 'kpart_s*', '*_s*.json')):
    if re.search(r'kpart_s\d+r?[/\\]', g):
        d = json.load(open(g)); F[(d['arm'], d['seed'])] = d
def pt(arm, s, step):
    return next(c for c in F[(arm, s)]['curve'] if c['step'] == step)
def ci(x):
    n = len(x); m = sum(x) / n; sd = math.sqrt(sum((v - m) ** 2 for v in x) / (n - 1)); h = 2.200985 * sd / math.sqrt(n)
    return f'{m:+.4f} [{m - h:+.4f}; {m + h:+.4f}]'
for step in (30000, 100000, 300000):
    tr = [pt('grow100', s, step)['train_acc'] - pt('scratch', s, step)['train_acc'] for s in range(12)]
    te = [sum(pt('grow100', s, step)['new_in']) / 8 - sum(pt('scratch', s, step)['new_in']) / 8 for s in range(12)]
    print(f'шаг {step:6d}: grow100 − scratch, train_acc {ci(tr)};  new_in (8 задач) {ci(te)}')
