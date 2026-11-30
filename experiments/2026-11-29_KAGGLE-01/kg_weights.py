"""KAGGLE-01: веса опоры, выведенные после теста (совет 53), — скриптом из kg_power.json, чтобы числа отчёта сверялись с файлом.
  python3 kg_weights.py → weights_derived.json"""
import json, math, os
H = os.path.dirname(os.path.abspath(__file__)); W = json.load(open(os.path.join(H, 'kg_power.json')))
k3 = W['K3']; pw3 = k3['наименьший интересный эффект']['выше нуля']; f3 = k3['эффекта нет'].get('выше нуля', 0.0)
k4 = W['K4']; s0 = k4['эффекта нет']['не выше границы']; s5 = k4['наименьший интересный эффект']['не выше границы']
out = dict(K1=W['weights']['K1']['bits_if_confirmed'], K2=W['weights']['K2']['bits_if_confirmed'],
           K3_max_rule=round(math.log2(pw3 / max(0.005, f3)), 2), K3_nominal=round(math.log2(pw3 / 0.005), 2), K3_power=pw3, K3_false_mc=f3,
           K4_pilot_spread_only=round(math.log2(s0 / s5), 2), K4_registry=0.0)
json.dump(out, open(os.path.join(H, 'weights_derived.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1); print(out)
