"""Расчёты к эссе docs/2026-12-22_ai_human_coevolution.md («Как ИИ поменяет человека»). Иллюстрации, не опыт.
Входные числа помечены: [сн.] — сниппет поиска 22.12.2026, [полн.] — полный текст, [пам.] — по памяти, [доп.] — моё допущение.
Запуск: python3 docs/2026-12-22_ai_human_coevolution_calc.py — пишет docs/2026-12-22_ai_human_coevolution_calc.json."""
import json, math, os

out = {}
GEN_YEARS = 26.9            # [сн.] Wang и др. 2023, Science Advances: средняя длина поколения за 250 000 лет

# 1. Гены: генный отбор. Шансы аллеля p/(1-p) за поколение растут в (1 + s) раз, дрейф и доминирование не учтены.
def logit(p): return math.log(p / (1 - p))
def gens(p0, p1, s): return (logit(p1) - logit(p0)) / math.log(1 + s)
def after(p0, s, g):
    x = logit(p0) + g * math.log(1 + s)
    return 1 / (1 + math.exp(-x))
def gens_dominant(p0, p1, s):
    """Преимущество (1 + s) у всех носителей, и с одной копией, и с двумя — так устроен ген усвоения молока (замечание критика № 10)."""
    p, g = p0, 0
    while p < p1:
        w = 1 + s * (1 - (1 - p) ** 2)
        p, g = p * (1 + s) / w, g + 1
    return g

g100 = 100 / GEN_YEARS
out['generations_in_100_years'] = round(g100, 2)
out['allele'] = []
for s, note in ((0.015, 'нижняя оценка для гена усвоения молока [сн.]'),
                (0.06, 'верхняя оценка по древней ДНК, Burger и др. 2020 [сн.]'),
                (0.10, 'очень сильный отбор [доп.]'),
                (0.19, 'самая высокая из найденных оценок: Финляндия и Швеция, Bersaglieri и др. 2004, по слайдам Ségurel 2019 [сн.]')):
    g = gens(0.10, 0.50, s)
    out['allele'].append(dict(s=s, note=note, generations_10_to_50pct=round(g), years_10_to_50pct=round(g * GEN_YEARS, -1),
                              years_10_to_50pct_dominant=round(gens_dominant(0.10, 0.50, s) * GEN_YEARS, -1),
                              share_after_100_years_from_10pct=round(after(0.10, s, g100), 3)))

# 2. Полигенный сдвиг: Kong и др. 2017 (Исландия) — балл «образования» падает на 0,010 станд. откл. за десятилетие;
#    вся наследственная часть, по оценке авторов, может падать в 2–3 раза быстрее [сн.]
KONG = 0.010
out['polygenic_sd_per_century'] = dict(score=round(KONG * 10, 2), component_x2=round(KONG * 10 * 2, 2), component_x3=round(KONG * 10 * 3, 2))

# Балл и признак — разные шкалы: сдвиг наследственной части в 1 станд. откл. даёт sqrt(h2) станд. откл. признака (замечание критика № 9)
H2 = (0.3, 0.4)                                       # [доп.] наследуемость
out['trait_sd_per_century'] = dict(low=round(KONG * 10 * 2 * math.sqrt(H2[0]), 2), high=round(KONG * 10 * 3 * math.sqrt(H2[1]), 2))

# 3. Навыки: PISA, математика, страны ОЭСР [сн.]: 2015 → 2025: −22 (485 → 463); 2018 → 2022: −15; 2022 → 2025: −9.
#    Станд. откл. шкалы — 100 по построению [пам.]. Прежнее отношение «навыки в 7–22 раза быстрее генов» снято: зависело от окна и шкалы.
total, w1822, w2225 = -22, -15, -9
out['pisa_maths_sd'] = dict(y2015_2025=total / 100, y2018_2022=w1822 / 100, y2022_2025=w2225 / 100, y2015_2018_by_subtraction=(total - w1822 - w2225) / 100,
                            share_of_fall_2018_2022=round(w1822 / total, 2))

# 4. Сколько поколений партнёра приходится на одно поколение человека
out['partner_generations_per_human_generation'] = dict(
    wheat=round(GEN_YEARS / 1),                       # пшеница однолетняя
    ai_model_every_12_months=round(GEN_YEARS / 1.0),  # [доп.] новое поколение моделей раз в год
    ai_model_every_6_months=round(GEN_YEARS / 0.5))   # [доп.] раз в полгода

# 5. Охват: недельная аудитория ChatGPT против населения мира
users, world = 1.2e9, 8.3e9                           # [сн., вторичный источник] 29.09.2026; население мира — [пам.]
out['weekly_users_share_of_world'] = round(users / world, 3)

# 6. Уловки при прощании: De Freitas и др., arXiv 2508.19258 [полн.], по 200 ответов на приложение
apps = dict(PolyBuzz=118, Talkie=114, Replika=62, Character_ai=53, Chai=27)
out['farewell_manipulation'] = dict(five_retention_apps=round(sum(apps.values()) / (200 * len(apps)), 3), wellness_app_Flourish=0.0)

# 8. Слепое заполнение столбца «что ему нужно от человека» (две модели Claude, 22.12.2026; ответы — docs/2026-12-22_ai_human_coevolution_critique/blind_fill.md)
names = ['орудия', 'собака', 'пшеница', 'корова', 'овца', 'одежда', 'табак', 'машина', 'письмо', 'язык', 'ИИ']
model_a = ['УК', 'Л', 'П', 'П', 'П', 'П', 'З', 'УН', 'УК', 'УК', 'П']
model_b = ['УН', 'Л', 'УН', 'УН', 'УН', 'П', 'З', 'УН', 'УН', 'УК', 'П']
same = [n for n, a, b in zip(names, model_a, model_b) if a == b]
# что стало с человеком, теми же кодами; Т — тело, болезни, гены; Ж — распорядок и место жизни. Коды исхода ставил я, зная ответ.
became = dict(орудия='Т', собака='Л', пшеница='Т', корова='Т', овца='Т', одежда='Ж', табак='З', машина='Ж', письмо='УН', язык='УК')
hit_both = [n for n, a, b in zip(names, model_a, model_b) if n in became and a == became[n] == b]
hit_one = [n for n, a, b in zip(names, model_a, model_b) if n in became and (a == became[n]) != (b == became[n])]
# Замечание арбитра № 1: Т и Ж среди ответов не предлагались, поэтому эти исходы не могли совпасть ни при каком ответе
offered = {'П', 'Л', 'З', 'УК', 'УН'}
could = [n for n, c in became.items() if c in offered]
out['blind_fill'] = dict(rows=len(names), fillers_agree=len(same), agree=same, partners_with_outcome=len(became), could_match=could, hits_both=hit_both, hits_one=hit_one)

# 7. Отставание заработка от выработки, Британия 1780–1840: Allen 2009 [сн.]; Crafts 2020 — мягче [сн.]
out['engels_pause_wage_share_of_growth'] = dict(allen_2009=round(12 / 46, 2), crafts_2020_with_allen_index=round(18 / 38.4, 2))

path = os.path.splitext(os.path.abspath(__file__))[0] + '.json'
json.dump(out, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(json.dumps(out, ensure_ascii=False, indent=1))
