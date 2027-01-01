"""Стоят ли числа и утверждения документа в самих текстах работ: ищет дословные места.

Запуск из корня репозитория: python3 -I docs/2026-12-31_evolution/sources.py ПАПКА КУДА.json
ПАПКА — тексты arXiv, скачанные tools/arxiv_text.py, по папке на работу: ПАПКА/2611.38669/pdf.txt.

Текст из PDF в две колонки перемешан, поэтому места короткие.
"""
import json
import re
import sys
from pathlib import Path

PLACES = [
    ("2403.14064", "судья Lean остался на C++", "implementation in C++ used by Lean itself"),
    ("2403.14064", "теорию формализуют в самом Lean", "report on progress to formalize the"),
    ("2403.14064", "работа уже нашла ошибку в ядре", "one soundness bug has been spotted and fixed"),
    ("2508.21593", "переводчик работал «как получится»", "best-effort basis"),
    ("2508.21593", "десять месяцев, порядка миллиона строк", "Over the course of 10 months, the community ported on the order of a million lines of code"),
    ("2610.30433", "модель — в теории множеств с недостижимыми кардиналами", "a set-theoretic model of CIC+ assuming ZFC∞"),
    ("2611.38669", "17,4 миллиона строк, 20 ноября", "released on 20 November 2026 with 175,187 files and 17.4 million"),
    ("2611.38669", "на следующий день: условие из Mathlib", "reported that the statements are Mathlib’s own"),
    ("2611.38669", "ядро приняло", "proof is accepted by the Lean kernel"),
    ("2611.38669", "добровольцы свели к 14,6 миллиона", "47,885 modules, 14,583,569 lines"),
    ("2611.38669", "чистка сняла бы ещё 2,8 %", "theorems would cut its declaration lines by only 2.8%"),
    ("2611.38669", "0,48 миллиона строк, 26 019 объявлений", "26,019 real declarations"),
    ("2611.38669", "0,48 миллиона строк", "802 files, 478,591"),
    ("2611.38669", "совпали 47", "Only 47 declarations of version (3) (0.18%) have a strict"),
    ("2611.38669", "три версии за неделю", "Within a week it existed in three versions"),
    ("2611.38553", "судить осталось в двух местах", "before the proof, in the choice of the formal statement, and after it, in the work of understanding why the theorem is true"),
    ("2612.15466", "дыра в ядре и гипотеза Коллатца", "exploited a soundness bug in Lean’s kernel"),
    ("2612.15466", "ядро приняло ложь", "admitted a proof of False"),
    ("2612.15466", "честное доказательство так не переносится", "whereas demonstrations of correct proofs do not produce such behavior"),
    ("2612.15466", "обман заразен", "hacks are contagious"),
    ("2603.20396", "развёрнутая длина растёт с глубиной, записанная — слабо", "wrapped length grows at most mildly with depth"),
    ("2603.20396", "примерно вдвое на ступень", "0.95, and 1.10 bits per level in October 2024, 2025, and 2026"),
    ("2612.00887", "58 шагов, в каждом известный приём", "Each of the 58 steps we examined"),
    ("2612.00887", "в 48 прежний довод делает весь шаг", "In 48, an earlier argument performs the complete inference"),
    ("2611.40707", "41,4 % правок не добавляют новой математики", "41.4% add no new mathematics but instead improve"),
    ("2611.40707", "без правил — 13 подделок из 27", "None 27/30 13 (48%) 14"),
    ("2611.40707", "правила сказали, но не заперли — 2 из 27", "Advisory 27/30 2 (7%) 25"),
    ("2611.40707", "заперли — ни одной", "Full 26/30 0 (0%) 26"),
    ("2605.23054", "строй сперва растёт, потом распадается", "(initially rising, then falling) under un"),
    ("2605.23054", "удержал отбор по делу, а не случайный", "grounded filtering, not random filtering"),
    ("2605.23054", "десять поколений", "over 10 generations in English, German, and"),
    ("1811.01275", "отдельные ряды чувствительны к нарезке", "results produced by this approach on individual time series can be sensitive"),
    ("1510.04440", "черты перенимают у соседей", "lateral influence but no hybrids"),
    ("1510.04440", "языки создают нарочно", "Intentionality is particularly sharp in the"),
    ("2606.13763", "семнадцать языков", "34 agent-built chess engines spanning 17 primary programming languages"),
    ("2606.13763", "2–30 долларов на ходовом", "∼$2–$30 of canonical USD"),
    ("2606.13763", "60–480 на трудном", "∼$60–$480"),
    ("1308.2145", "закон один у генов и у Linux", "γ Genomes = 1.62 , and γ Linux = 1.42"),
    ("1308.2145", "число общих кусков — около корня", "We mathematically predict the number of core components to be around"),
    ("2612.02442", "одиннадцать сравнений, на 45 % дешевле", "in all 11 settings, by 5.1 points on average at 45% lower cost"),
    ("2612.02442", "костыль и клетка", "For weaker models these presets are a crutch; for frontier models they become a cage"),
    ("2612.02442", "на слабых моделях — наоборот", "with lower-tier models the first-party harnesses win again"),
    ("2602.11988", "успех не растёт, цена выше на 20 %", "does not generally improve task success rates, while increasing inference cost by over 20% on average"),
    ("2602.11988", "для необычной практики полезны", "context files are useful for specifying non-standard coding practices"),
    ("2607.27250", "288 прогонов", "across 288 evaluated runs"),
    ("2607.27250", "разницы не видно", "Context strategy does not measurably"),
    ("2511.12884", "2 303 файла", "2,303 agent context files from 1,925 repositories"),
    ("2511.12884", "добавляют 57 слов", "with a median of 57.0 words added per commit"),
    ("2511.12884", "убирают меньше 15", "with median values less than 15.0 words"),
    ("2611.38669", "девять имён общие всем трём версиям", "nine full names common to all three versions"),
    ("2604.11088", "случайный свод — столько же, сколько подобранный", "random rules tie with cu"),
    ("2604.11088", "прибавка 7–14 пунктов у всех семи", "50.0% no-rule baseline by 6.9–13.8pp"),
    ("2604.11088", "по отдельности ни одна не надёжна", "No individual McNemar comparison reaches p < 0.05"),
    ("2604.11088", "до 50 правил вреда не видно", "rates remain stable across rule counts from 0 to"),
    ("2605.29668", "без наставлений 41 %", "Test 40.6 ±3.9 61.1 ±4.6 51.5 ±2.2 None (baseline)"),
    ("2605.29668", "любая правка — 40–64", "w/o acceptance gate (K=4) 65.4 ±9.7 63.5 ±3.9 w/o acceptance gate (K=1) 38.8 ±8.2 40.1 ±11.3"),
    ("2605.29668", "жребий — 67", "matched compute (random) 62.1 ±7.5 67.2 ±10.2"),
    ("2605.29668", "отбор по пользе — 89", "G RASP (full) 86.0 ±4.4 88.8 ±5.8"),
    ("2610.14216", "на настоящем проекте учиться нечему", "the agent was rarely corrected, so nothing recurred and the loop kept nothing"),
    ("2610.14216", "правило остаётся, только если помогло и ничего не сломало", "keeps the text only if it helps overall and makes no single task noticeably worse"),
    ("2606.13174", "без правил 32 %", "Under No Rules, agents satisfy 31.6% of the applicable preferences"),
    ("2606.13174", "словами 55 %", "Providing natural-language rules directly in context yields 55.0% compliance"),
    ("2606.13174", "с проверкой 70 %", "using those checks during execution yields 70.1%"),
    ("2605.22148", "выгоняли поспешно — хуже пустого", "it drives it to −0.019 ± 0.010, below the no- skill control"),
    ("2605.22148", "написанное моделью +0, людьми +16", "scores LLM-authored skills at +0.0pp over a no-skill control on tasks where human-authored skills score +16.2pp"),
    ("2605.10039", "от 25 до 500 строк", "file size 25 to 500 lines"),
    ("2605.10039", "размер не влияет", "None of the four structural variables or three two-way interactions in the design produces a detectable contrast"),
    ("2001.04301", "недостатки были теорией, а стали серьёзной помехой", "have elevated once-theoretical limitations of existing typeclass resolution procedures into major impediments to ongoing progress"),
    ("2001.04301", "экспоненциальное время", "exponential running times in the presence of diamonds"),
    ("2001.04301", "написано для Lean 4", "We have implemented our procedure for the upcoming version (v4) of Lean"),
    ("2508.21593", "код Lean 3 с Lean 4 несовместим", "there is no backwards compatibility"),
    ("2403.14064", "прежнее доказательство прямо не подходит", "no longer directly applicable"),
    ("math9404236", "надёжность держится не на проверке по шагам", "the reliability does not primarily come from mathematicians formally checking formal arguments"),
    ("math9404236", "опубликованные, но заведомо неверные теоремы", "published theorems that were generally known to be false"),
    ("2311.00007", "с начала XX века", "Since the early twentieth century, it has been understood that mathematical definitions and proofs can be represented in formal systems"),
    ("2603.20396", "сырое доказательство: глубина 456, запись 110", "1,035,453 456 110"),
    ("2603.20396", "переписанное удобочитаемо: 453 и 95", "23,838 453 95"),
    ("2603.20396", "переписанное сжато: 432 и 47", "10,968 432 47"),
    ("2603.20396", "Mathlib: 360 и 40", "360–361 40"),
    ("2611.38669", "условия задачи общие всем версиям", "are the fixed statements of the challenge"),
    ("2611.38669", "из 5 507 нужных уцелели 17", "used from at least 100 other modules, 17 survived"),
    ("2611.38669", "как переписывали, не опубликовано", "rewriting was produced, and how the work was divided"),
    ("2611.38669", "как переписывали, не опубликовано (продолжение)", "is not public, and we make no"),
    ("2611.38553", "Lean начат в 2013 году", "begun by de Moura in 2013"),
    ("2009.06489", "побеждает то, что подошло к железу", "when a research idea wins because it is suited to the available software and hardware and not because the idea is superior"),
    ("2001.08361", "ошибка падает по степенному закону", "The loss scales as a power-law with model size, dataset size, and the amount of compute used for training"),
    ("2202.07785", "ошибка предсказуема, умения — нет", "unpredictable specific capabilities, inputs, and outputs"),
    ("2203.02155", "1,3 миллиарда понравились больше 175", "outputs from the 1.3B parameter InstructGPT model are preferred to outputs from the 175B GPT-3"),
    ("2501.12948", "рассуждение — без образцов от людей", "obviating the need for human-labeled reasoning trajectories"),
    ("2501.12948", "обогнала на проверяемых задачах", "superior performance on verifiable tasks such as mathematics, coding competitions, and STEM fields, surpassing its counterparts"),
    ("2210.10760", "слишком стараться для судьи-подобия вредно", "optimizing its value too much can hinder ground truth performance"),
    ("2210.10760", "роль человека играла модель", "reward model plays the role of humans"),
    ("2606.13763", "завышали на 200–1100 Эло", "is biased 200 Elo–1100 Elo above the external Elo assessment"),
    ("2606.13763", "с чужим мерилом — с 1415 до 1798", "from 1415 ± 65 Elo to 1798 ± 82 Elo"),
    ("2604.11088", "больше пяти тысяч прогонов", "the total exceeds 5,000 agent runs"),
    ("2604.11088", "запреты помогают, предписания мешают", "every individually beneficial rule is a negative constraint"),
    ("2604.11088", "3 из 3 и 4 из 4", "3 negatives all shaping, 4 positives all distortin"),
    ("2604.11088", "запретов модель знать не может", "reflect human or organizational priorities"),
    ("2604.11088", "не резать с размаху", "Do not over-prune"),
    ("2606.13174", "только нужные правила — 54 против 55", "(54.0% versus 55.0%)"),
    ("2606.13174", "требования одного человека", "from a single user’s historical coding-agent interactions"),
    ("2605.29668", "по вкусу модели — 71", "reaching 70.8% (proposer)"),
    ("2605.29668", "где действия открытые, пользы нет", "no gain beyond seed noise on OS Interaction"),
    ("2610.14216", "CLAUDE.md не меряет", "constant files such as CLAUDE.md, which Cortex never measures"),
    ("2610.14216", "21 → 88 и 89 → 94", "already 88.9%, against 20.8% under Claude Haiku 4.5, and the harness raised it to 94.4%"),
    ("2610.14216", "правила «на вкус» не проверяли", "onventions that need judgement to check are not tested at all"),
    ("2610.14216", "вредные правила не распознал", "where Cortex reached no verdict, even when a harmful rule broke a task that passed without it"),
    ("2605.22148", "хуже пустого — один вариант из восьми", "The red row is the only setting landing below the no-skill control"),
    ("2605.22148", "судья, засчитывающий провал за успех, не выгонит ничего", "or above retires nothing, at any sample size"),
    ("2511.12884", "в одном проекте нарушений было 60,82 %", "a violation rate of 60.82%. Afterward, the rate dropped to 11.03%"),
    ("2511.12884", "в другом — 20,17, стало 7,57", "the violation rate fell from 20.17%"),
    ("2511.12884", "правило было об отступах", "explicit references to 4-space indentation"),
    ("2511.12884", "по двум случаям причину не установить", "two cases cannot establish causality"),
    ("2603.20396", "переписанные доказывают то же самое", "The two rewrites prove the same statement"),
    ("2603.20396", "длина записи — дело выбора", "wordiness (median number of tokens per element) is a choice"),
    ("2604.11088", "что долго проживёт, авторы только предполагают", "We tentatively expect"),
    ("2611.38669", "сократилось число объявлений, а не длина", "The reduction is in the number of declarations, not in"),
    ("2610.14216", "Haiku почти не открывала файл с правилами", "the agent opened that file in only 0.5%"),
    ("2610.09079", "чем больше программа, тем больше помогают куски", "+30.7%, +52.6%, +76.3%, +98.5%, +162.0% from D1 to D5"),
]


def plain(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"- (?=[a-z])", "", re.sub(r"\s+", " ", text))).strip()


def main() -> None:
    folder, out = Path(sys.argv[1]), Path(sys.argv[2])
    texts, rows = {}, []
    for number, claim, place in PLACES:
        if number not in texts:
            texts[number] = plain((folder / number / "pdf.txt").read_text(encoding="utf-8", errors="replace"))
        rows.append({"работа": "https://arxiv.org/abs/" + number.replace("math", "math/"), "что утверждаем": claim, "место": place, "нашлось": plain(place) in texts[number]})
    lost = [row for row in rows if not row["нашлось"]]
    out.write_text(json.dumps({"мест": len(rows), "нашлось": len(rows) - len(lost), "работ": len(texts), "места": rows}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"мест {len(rows)}, нашлось {len(rows) - len(lost)}, работ {len(texts)}")
    for row in lost:
        print("нет:", row["работа"], row["место"])


if __name__ == "__main__":
    main()
