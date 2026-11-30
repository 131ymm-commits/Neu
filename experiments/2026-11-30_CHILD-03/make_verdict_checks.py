"""CHILD-03: собирает verdict_checks.json — какие проверки получают вердикт (RULES_AMENDED.md §4) — из файлов мощности. Без суждения:
  блок А, повтор (R1, H2, H3) — вердикт всегда;
  блок А, новые (H4, Ht, Hc) — при мощности на наименьшем интересном эффекте (0,05; у Ht — 0,12, поправка 2) не ниже 0,5 по архиву (power03a.json);
  блок Б (R1c, H2c) — при мощности не ниже 0,5 по пилоту (power03.json); H3c и H4c — описание при любой мощности.
  python3 make_verdict_checks.py  → verdict_checks.json"""
import json, os
H = os.path.dirname(os.path.abspath(__file__))
A = json.load(open(os.path.join(H, 'power03a.json'), encoding='utf-8'))['weights']; B = json.load(open(os.path.join(H, 'power03.json'), encoding='utf-8'))['weights']
MIN = 0.5
flags = {k: True for k in ('R1', 'H2', 'H3')}
flags.update({k: bool(A[k]['power_at_sesoi'] >= MIN) for k in ('H4', 'Ht', 'Hc')})
flags.update({k: bool(B[k]['power_at_sesoi'] >= MIN) for k in ('R1c', 'H2c')})
flags.update({'H3c': False, 'H4c': False})
power = {k: A[k]['power_at_sesoi'] for k in ('R1', 'H2', 'H3', 'H4', 'Ht', 'Hc')}; power.update({k: B[k]['power_at_sesoi'] for k in ('R1c', 'H2c', 'H3c', 'H4c')})
out = dict(gets_verdict=flags, power_at_sesoi=power, min_power=MIN,
           rule='RULES_AMENDED.md §4 и поправка 2: повтор — вердикт всегда; новые проверки — при мощности на наименьшем интересном эффекте (0,05; у Ht — 0,12) не ниже 0,5 (из двух схем сдвига — меньшая); H3c и H4c — описание')
json.dump(out, open(os.path.join(H, 'verdict_checks.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(json.dumps(flags, ensure_ascii=False)); print(json.dumps(power, ensure_ascii=False))
