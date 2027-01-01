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
    ("2603.20396", "глубина 362", "The maximum depth is 362"),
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
    ("2611.38669", "прежними остались сами теоремы", "are the fixed statements of the challenge"),
    ("2611.38669", "девять имён общие всем трём версиям", "nine full names common to all three versions"),
    ("2604.11088", "случайный свод — столько же, сколько подобранный", "random rules tie with cu"),
    ("2604.11088", "прибавка 7–14 пунктов у всех семи", "50.0% no-rule baseline by 6.9–13.8pp"),
    ("2604.11088", "по отдельности ни одна не надёжна", "No individual McNemar comparison reaches p < 0.05"),
    ("2604.11088", "до 50 правил вреда не видно", "rates remain stable across rule counts from 0 to"),
    ("2605.29668", "без наставлений 41 %", "Test 40.6 ±3.9 61.1 ±4.6 51.5 ±2.2 None (baseline)"),
    ("2605.29668", "любая правка — 40–64", "w/o acceptance gate (K=4) 65.4 ±9.7 63.5 ±3.9 w/o acceptance gate (K=1) 38.8 ±8.2 40.1 ±11.3"),
    ("2605.29668", "жребий — 67", "matched compute (random) 62.1 ±7.5 67.2 ±10.2"),
    ("2605.29668", "отбор по пользе — 89", "G RASP (full) 86.0 ±4.4 88.8 ±5.8"),
    ("2610.14216", "слабой +67, сильной +6, от −3 до +14", "gained +5.6 points [−2.8, +13.9] where it had gained +66.7"),
    ("2610.14216", "на настоящем проекте учиться нечему", "the agent was rarely corrected, so nothing recurred and the loop kept nothing"),
    ("2610.14216", "правило остаётся, только если помогло и ничего не сломало", "keeps the text only if it helps overall and makes no single task noticeably worse"),
    ("2606.13174", "без правил 32 %", "Under No Rules, agents satisfy 31.6% of the applicable preferences"),
    ("2606.13174", "словами 55 %", "Providing natural-language rules directly in context yields 55.0% compliance"),
    ("2606.13174", "с проверкой 70 %", "using those checks during execution yields 70.1%"),
    ("2605.22148", "без присмотра хуже пустого", "growing until injecting a skill scores worse than injecting nothing"),
    ("2605.22148", "выгоняли поспешно — хуже пустого", "it drives it to −0.019 ± 0.010, below the no- skill control"),
    ("2605.22148", "написанное моделью +0, людьми +16", "scores LLM-authored skills at +0.0pp over a no-skill control on tasks where human-authored skills score +16.2pp"),
    ("2605.10039", "от 25 до 500 строк", "file size 25 to 500 lines"),
    ("2605.10039", "размер не влияет", "None of the four structural variables or three two-way interactions in the design produces a detectable contrast"),
]


def plain(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"- (?=[a-z])", "", re.sub(r"\s+", " ", text))).strip()


def main() -> None:
    folder, out = Path(sys.argv[1]), Path(sys.argv[2])
    texts, rows = {}, []
    for number, claim, place in PLACES:
        if number not in texts:
            texts[number] = plain((folder / number / "pdf.txt").read_text(encoding="utf-8", errors="replace"))
        rows.append({"работа": f"https://arxiv.org/abs/{number}", "что утверждаем": claim, "место": place, "нашлось": plain(place) in texts[number]})
    lost = [row for row in rows if not row["нашлось"]]
    out.write_text(json.dumps({"мест": len(rows), "нашлось": len(rows) - len(lost), "работ": len(texts), "места": rows}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"мест {len(rows)}, нашлось {len(rows) - len(lost)}, работ {len(texts)}")
    for row in lost:
        print("нет:", row["работа"], row["место"])


if __name__ == "__main__":
    main()
