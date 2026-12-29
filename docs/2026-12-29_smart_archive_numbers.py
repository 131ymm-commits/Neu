"""Числа документа «Умный архив» из наших же ответов ONION-10 и из чужих описаний (29.12.2026). Новых прогонов нет.
Запуск: python3 -B docs/2026-12-29_smart_archive_numbers.py [ПАПКА]  → docs/2026-12-29_smart_archive_numbers.json
ПАПКА — скачанные locomo10.json и errors.json из github.com/dial481/locomo-audit; без неё раздел о тесте LoCoMo берётся из прежнего ответа.
Чужие числа вписаны сюда руками с дословной строкой источника; свои читаются из json."""
import json
import math
import random
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent; OUT = Path(__file__).with_suffix(".json")
N = json.loads((ROOT / "experiments/2026-12-28_ONION-10/numbers.json").read_text()); P = N["место"]; Z = P["архив, байт"]; answer = {}


def touched():
    """Сколько файла программ поднято в память: все 18 запущены и ждут просьбы. Три химеры и одна из них на другой машине, по три замера."""
    rows = []
    for tag in ("onion10_chimera", "onion10_chimera_b", "onion10_chimera2", "onion10_chimera3"):
        m = json.loads((ROOT / f"gha_out/{tag}/measure.json").read_text()); size = {a: sum(v.values()) for a, v in m["части файла"].items()}; alone = sum(v for a, v in size.items() if a != "chimera")
        if len(size) != 19: raise SystemExit(f"{tag}: программ не 18")
        for way in ("обычная, раздельно", "обычная, химера", "закреплённая, химера"):
            for shot in m["память"][way]:
                if shot["не ответили"]: raise SystemExit(f"{tag}: кто-то не ответил")
                k = {x: shot["виды"][f"программа: {x}"] * 1024 for x in ("Rss", "Pss", "Private_Dirty")}
                # у программ по одной страницы ни с кем не делятся: Rss и есть поднятое. У химеры страница, которую держат несколько процессов, входит в Pss один раз; переписанные под себя копии вычтены
                rows.append((way, tag, k["Rss"] / alone if way.endswith("раздельно") else (k["Pss"] - k["Private_Dirty"]) / size["chimera"]))
    return {way: {"замеров": len(v := [r for w, _, r in rows if w == way]), "от": round(min(v), 3), "до": round(max(v), 3), "середина": round(sorted(v)[len(v) // 2 - 1] / 2 + sorted(v)[len(v) // 2] / 2, 3)} for way in dict.fromkeys(w for w, _, _ in rows)}


answer["поднято в память после запуска, доля файлов"] = touched()
base, chim = P["раздельно из общей базы, байт"], P["химера, байт"]; zb, zc = Z["раздельные, zstd с памятью 2 ГБ"], Z["химера, zstd с памятью 2 ГБ"]
answer["выигрыш химеры, МБ"] = {"готовые файлы": round((base - chim) / 1e6, 1), "доля": round(chim / base, 3), "сжатые zstd": round((zb - zc) / 1e6, 1), "доля сжатых": round(zc / zb, 3), "лучший архив каждого: доля": round(min(Z["химера, xz -9"], zc) / min(Z["раздельные, xz -9"], zb), 3)}
answer["кто даёт экономию, zstd"] = {"всего с порознь, МБ": round((base - zc) / 1e6), "из них один архиватор": round((base - zb) / 1e6), "доля архиватора": round((base - zb) / (base - zc), 3), "она же, если химеру сжать xz": round((base - zb) / (base - Z["химера, xz -9"]), 3), "остаток порознь, доля": round(zb / base, 3), "остаток химеры, доля": [round(zc / base, 3), round(Z["химера, xz -9"] / base, 3)]}
raw, one = P["раздельно, байт"], N["место"]["архив каждой по отдельности, байт"]["Р"]
# «раздельно» — каждая программа сама по себе, но уже переведённая в ONION-09 на общую ревизию библиотеки и без настроек сборки издателя; выпусков издателя ONION-10 не мерил
answer["отдельные программы и химера, xz"] = {"готовы, МБ": round(raw / 1e6), "сжаты каждая отдельно, МБ": round(one / 1e6), "химера сжата, МБ": round(Z["химера, xz -9"] / 1e6), "во сколько раз меньше": {"одно сжатие": round(raw / one, 2), "одна химера": round(raw / chim, 2), "химера поверх сжатия": round(one / Z["химера, xz -9"], 2), "оба": round(raw / Z["химера, xz -9"], 2)}, "химера убирает у сжатых": {"доля": round(1 - Z["химера, xz -9"] / one, 3), "МБ": round((one - Z["химера, xz -9"]) / 1e6)}, "химера убирает у несжатых, доля: к отдельным и к собранным из общей базы": [round(1 - chim / raw, 3), round(1 - chim / base, 3)]}
answer["четыре состояния, МБ"] = {"готовы, по одной из общей базы": round(base / 1e6), "готовы, химера": round(chim / 1e6), "сжаты, по одной из общей базы": round(zb / 1e6), "сжаты, химера zstd": round(zc / 1e6), "сжаты, химера xz": round(Z["химера, xz -9"] / 1e6), "исходный текст с данными, сжат": round(N["база до печати"]["сжато xz -9, байт"]["всё"] / 1e6)}
own = N["нужное одной программе"]; answer["отпечатки"] = {"нужно одной программе, МБ": round(own["всего"] / 1e6), "из них перепечатка чужого, МБ": round(own["те же функции, что у других, но свой отпечаток"] / 1e6), "доля": round(own["те же функции, что у других, но свой отпечаток"] / own["всего"], 3)}
answer["слияние одинакового машинного кода"] = {"химера, доля": round(P["слитая: химера, байт"] / chim, 3)}

# DwarFS, README, ветка main, прочитано 29.12.2026: «original size: 47.65 GiB, dedupe: 28.2 GiB (1782826 files), segment: 15.19 GiB», «filesystem: 4.261 GiB», «compressed filesystem: 273 blocks/430.9 MiB written»;
# «original size: 1007 MiB, dedupe: 31.05 MiB (1617 files), segment: 47.23 MiB», «filesystem: 928.4 MiB», «compressed filesystem: 59 blocks/287 MiB written»; SquashFS там же: 4748902400 байт и 363.22 Mbytes
for name, whole, files, parts, left, packed, squash in (("1139 сборок одного языка Perl", 47.65 * 1024, 28.2 * 1024, 15.19 * 1024, 4.261 * 1024, 430.9, 4748902400 / 2**20), ("разные программы одной системы Raspberry Pi", 1007, 31.05, 47.23, 928.4, 287, 363.22)):
    answer[f"DwarFS: {name}"] = {"одинаковые файлы, доля": round(files / whole, 3), "одинаковые куски, доля": round(parts / whole, 3), "оба шага": round((files + parts) / whole, 3), "сжатие остатка": round(packed / left, 3), "итог": round(packed / whole, 4), "SquashFS, итог": round(squash / whole, 3)}
# запуск 1139 программ из образа: повторный «342.2 ms» и «347.0 ms» против «302.0 ms» и «302.5 ms»; первый после подключения, 20 разом: «1.149 s» (zstd) и «9.004 s» (lzma)
answer["DwarFS: запуск"] = {"повторный, во сколько раз дольше": [round(342.2 / 302.0, 3), round(347.0 / 302.5, 3)], "первый: мс на программу": round(1149 / 1139, 2), "первый: lzma к zstd": round(9.004 / 1.149, 1)}
# PROOF, 2609.06383: таблица 4 «PROOF | 126,743» слов на Seaborn, таблица 1 — 24,154 непустых строк
answer["PROOF: слов описания на непустую строку кода"] = round(126743 / 24154, 2)
# там же, таблица 4: «RPG-Encoder | 18,206»; таблица 2, Seaborn: «RPG-Encoder 3.49%» с первой попытки против «PROOF 83.5%»
answer["описание короче, чем у PROOF, раз"] = round(126743 / 18206, 1)
# DwarFS, README, раздел With EROFS, то же собрание Perl, 47.49 GiB: «2.3G … lzma9.erofs», «5.8G … lz4hc-dedupe.erofs», «806.2 MiB written». Блок 1 МиБ — у EROFS с lzma и у DwarFS; у быстрого EROFS блок обычный
answer["EROFS и DwarFS, доля от исходного"] = {"EROFS, lzma, блок 1 МиБ": round(2.3 / 47.49, 3), "EROFS, lz4 с поиском повторов, блок обычный": round(5.8 / 47.49, 3), "DwarFS, lzma, блок 1 МиБ": round(806.2 / 1024 / 47.49, 3)}
# CERN, 2303.16675: «12.4 Gigabytes instead of 5.2 Terabytes for the whole LHCb repository», «846 Mb of files were needed to run 3 Gauss (v49r20) workloads», «sufficient to run 97% of the Gauss workloads analyzed: 0.24%»
answer["CERN: доля хранилища"] = {"набор для машины": round(12.4 / 5200, 4), "файлы трёх задач": round(0.846 / 5200, 6)}


def project_map(until="e927f80f"):
    """Сколько раз правили карту проекта и переписывали ли её с нуля. История — до сегодняшних правок."""
    log = subprocess.run(["git", "log", "--numstat", "--format=%h", until, "--", "docs/PROJECT_MAP.md"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    rows = [(int(a), int(b)) for a, b in re.findall(r"^(\d+)\t(\d+)\t", log, re.M)]; text = subprocess.run(["git", "show", f"{until}:docs/PROJECT_MAP.md"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return {"правок": len(rows), "строк добавлено": sum(a for a, _ in rows), "строк убрано": sum(b for _, b in rows), "самая большая замена, строк": max(b for _, b in rows), "строк сейчас": text.count("\n")}


answer["карта проекта"] = project_map()

# Мои вердикты по 12 случайным находкам аудита: портит ли неверный ключ балл верного ответа. Прочитано 29.12.2026 по тексту разговоров.
READ = {"locomo_9_qa1": "спорно", "locomo_8_qa103": "нет", "locomo_3_qa43": "да", "locomo_4_qa128": "спорно", "locomo_2_qa129": "спорно", "locomo_6_qa17": "спорно", "locomo_3_qa4": "спорно", "locomo_8_qa74": "да", "locomo_7_qa179": "спорно", "locomo_1_qa31": "да", "locomo_9_qa50": "спорно", "locomo_0_qa26": "нет"}


def locomo(folder):
    data = json.loads((folder / "locomo10.json").read_text()); bad = [x for x in json.loads((folder / "errors.json").read_text()) if x["error_type"] != "WRONG_CITATION"]
    kinds = Counter(q["category"] for c in data for q in c["qa"]); asked = sum(kinds[k] for k in (1, 2, 3, 4)); random.seed(20261229); sample = [x["question_id"] for x in random.sample(bad, 12)]
    if set(sample) != set(READ): raise SystemExit("выборка не та, которую я читал")
    seen = Counter(READ.values()); top = lambda n: round(100 * (1 - len(bad) * n / 12 / asked), 1)
    tail = lambda k, p: sum(math.comb(12, i) * p**i * (1 - p) ** (12 - i) for i in range(k + 1))

    def edge(ok, lo=0.0, hi=1.0):
        for _ in range(60): lo, hi = ((lo + hi) / 2, hi) if ok((lo + hi) / 2) else (lo, (lo + hi) / 2)
        return lo
    low, up = edge(lambda p: 1 - tail(seen["да"] - 1, p) < 0.025), edge(lambda p: tail(seen["да"] + seen["спорно"], p) > 0.025)  # границы Клоппера — Пирсона, 95 %
    words = lambda t: set(re.sub(r"[.,!?]", " ", str(t).lower()).split())

    def f1(a, b):
        a, b = words(a), words(b); both = len(a & b); return 2 * both / (len(a) + len(b)) if both else 0.0
    traps = [q["adversarial_answer"] for c in data for q in c["qa"] if q["category"] == 5]; wrong = sum(f1(t, "Not mentioned in the conversation") for t in traps) / len(traps)
    return {"вопросов с ответом": asked, "вопросов без ответа": len(traps), "неверных ответов в ключе по аудиту": len(bad), "потолок по аудиту": round(100 * (1 - len(bad) / asked), 2), "прочитано мной": dict(seen),
            "потолок по моему чтению, %": {"если портят и спорные": top(seen["да"] + seen["спорно"]), "если только явные": top(seen["да"])}, "он же с разбросом выборки из 12, %": [round(100 * (1 - len(bad) * up / asked), 1), round(100 * (1 - len(bad) * low / asked), 1)], "монета на вопросах без ответа, F1": round((1 + wrong) / 2, 3)}


# вопросы пяти видов: A-Mem (2502.12110, табл. 1, GPT-4o-mini, F1 в процентах: Multi Hop, Temporal, Open Domain, Single Hop, Adversarial) и HiGMem (2604.18349, табл. 1, F1 в долях, те же виды по порядку)
A_MEM = {"ReadAgent": (9.15, 12.60, 5.31, 9.67, 9.81), "MemoryBank": (5.00, 9.68, 5.56, 6.61, 7.36), "разговор целиком": (25.02, 18.41, 12.04, 40.36, 69.23), "A-Mem": (27.02, 45.85, 12.14, 44.65, 50.03)}
HIGMEM = {"ReadAgent": (0.09, 0.13, 0.05, 0.10, 0.10), "MemoryBank": (0.05, 0.10, 0.06, 0.07, 0.07), "разговор целиком": (0.25, 0.39, 0.12, 0.44, 0.30), "A-Mem": (0.27, 0.39, 0.10, 0.42, 0.54)}
answer["строки HiGMem и A-Mem совпали, видов вопросов из 5"] = {k: sum(abs(a / 100 - b) <= 0.0051 for a, b in zip(A_MEM[k], HIGMEM[k])) for k in A_MEM}
answer["прибавка химеры поверх сжатия, МБ на программу"] = round((one - Z["химера, xz -9"]) / 1e6 / 18, 1)
answer["LoCoMo"] = locomo(Path(sys.argv[1])) if len(sys.argv) > 1 else json.loads(OUT.read_text())["LoCoMo"]
OUT.write_text(json.dumps(answer, ensure_ascii=False, indent=1) + "\n"); print(json.dumps(answer, ensure_ascii=False, indent=1))
