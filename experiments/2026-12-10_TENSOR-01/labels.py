#!/usr/bin/env python3
"""ТЕНЗОР-01: слепая разметка клеток головами (идея, главная область, существенные и декоративные области).

  python3 labels.py prep --plan plan.json --proj LEAN_DIR --items items.json --out jobs.jsonl [--show KEY]
  python3 labels.py collect --export out.jsonl --out labels.json

items.json: [{"key": "<id клетки плана или путь контроля>", "row": "<строка>", "file": "<путь от LEAN_DIR>"}, …].
Ослепление: из исходника убираются заголовок TENSOR, все комментарии (--, /- -/, /-- -/, /-! -/) и пустые
строки подряд; пространство имён клетки (поле ns заголовка) заменяется на `Cell`. Имя файла, заявленная
область, идея и источник в промпт не попадают; формулировка строки — словами из plan.json.
Две постановки: L1 — каталог идей и список областей в порядке плана, сначала вопрос об идее; L2 — каталог и
области перемешаны (зерно — ключ клетки), сначала вопрос об областях, другие слова инструкции. Головы
одинаковые (одна модель), поэтому согласие L1 и L2 — устойчивость к постановке, а не независимое суждение;
точность меряется по контролям с известной идеей и по задуманным парам (plan.json).
Задания — для tools/run_sealed2.py (головы без инструментов, structured output по схеме).
"""
import argparse
import hashlib
import json
import random
import re
import sys
from pathlib import Path

HEADER_RE = re.compile(r"/-!\s*TENSOR\s*\n.*?-/", re.S)


def strip_block_comments(src: str) -> str:
    out, i, depth = [], 0, 0
    while i < len(src):
        if src.startswith("/-", i):
            depth += 1
            i += 2
            continue
        if depth and src.startswith("-/", i):
            depth -= 1
            i += 2
            continue
        if depth == 0:
            out.append(src[i])
        i += 1
    return "".join(out)


DECL_RE = re.compile(r"^[ \t]*(?:@\[[^\]]*\][ \t]*)?(?:(?:private|protected|noncomputable)[ \t]+)*"
                     r"(?:theorem|lemma|def|abbrev|instance|structure|inductive)[ \t]+([^\s:({\[]+)", re.M)


def own_names(s: str):
    """Имена своих объявлений клетки, кроме `cell`: имя — заявка автора клетки об идее, его прячем."""
    seen = []
    for m in DECL_RE.finditer(s):
        n = m.group(1)
        if n != "cell" and n not in seen:
            seen.append(n)
    return seen


def blind(src: str, ns: str) -> str:
    s = HEADER_RE.sub("", src)
    s = strip_block_comments(s)
    s = "\n".join(re.sub(r"\s*--.*$", "", ln) for ln in s.splitlines())
    if ns:
        s = s.replace(ns, "Cell")
    names = own_names(s)
    alias = {n: f"aux{k + 1}" for k, n in enumerate(names)}
    for n in sorted(names, key=len, reverse=True):
        s = re.sub(rf"\bCell\.{re.escape(n)}(?![\w'])", f"Cell.{alias[n]}", s)
        s = re.sub(rf"(?<![\w.']){re.escape(n)}(?![\w'])", alias[n], s)
    s = re.sub(r"\n{3,}", "\n\n", s).strip() + "\n"
    return s


def parse_ns(src: str) -> str:
    m = HEADER_RE.search(src)
    if not m:
        return ""
    for ln in m.group(0).splitlines():
        if ln.strip().startswith("ns:"):
            return ln.split(":", 1)[1].strip()
    return ""


def schema(domains, idea_ids):
    dom = sorted(domains)
    return {
        "type": "object",
        "properties": {
            "idea": {"type": "string", "enum": sorted(idea_ids) + ["other"]},
            "idea_other": {"type": "string"},
            "main_domain": {"type": "string", "enum": dom},
            "substantive_domains": {"type": "array", "items": {"type": "string", "enum": dom}},
            "decorative_domains": {"type": "array", "items": {"type": "string", "enum": dom}},
            "thin_wrapper": {"type": "boolean"},
            "wrapper_lemma": {"type": "string"},
            "confidence": {"type": "number", "minimum": 0, "maximum": 1},
        },
        "required": ["idea", "main_domain", "substantive_domains", "decorative_domains", "thin_wrapper",
                     "confidence"],
        "additionalProperties": False,
    }


def prompt(labeler, key, row, code, plan):
    r = plan["rows"][row]
    ideas = list(r["ideas"])
    doms = list(plan["domains"].items())
    if labeler == "L2":
        rng = random.Random(int(hashlib.sha256(key.encode()).hexdigest()[:8], 16))
        rng.shuffle(ideas)
        rng.shuffle(doms)
    cat = "\n".join(f"- {i['id']}: {i['name']} — {i['desc']}" for i in ideas)
    dl = "\n".join(f"- {k}: {v}" for k, v in doms)
    if labeler == "L1":
        head = ("Ты размечаешь доказательство. Ниже теорема и её доказательство на Lean 4 с библиотекой Mathlib.\n"
                "Ответь по тексту доказательства, не по догадке о том, каким оно «должно» быть.\n")
        qs = ("1. idea — какая идея из каталога лежит в основе доказательства (id), или other и одна фраза в "
              "idea_other.\n"
              "2. main_domain — область математики, чьи результаты несут ключевой шаг.\n"
              "3. substantive_domains — все области, результаты которых нужны по существу (без них рассуждение "
              "разваливается).\n"
              "4. decorative_domains — области, чьи результаты упомянуты, но доказательству не нужны (если есть).\n"
              "5. thin_wrapper — true, если всю работу делает одна лемма библиотеки Mathlib (не объявленная в этом "
              "файле), которая сама почти и есть эта теорема или её обобщение; её имя — в wrapper_lemma. "
              "Свои леммы файла обёрткой не считаются.\n"
              "6. confidence — уверенность в ответе на п. 1, от 0 до 1.\n")
    else:
        head = ("Задача: прочитать формальное доказательство (Lean 4, Mathlib) и описать, на чём оно держится.\n"
                "Смотри на то, какие факты реально используются в выводе, а не на то, что просто упомянуто.\n")
        qs = ("Сначала области:\n"
              "- substantive_domains: области, без результатов которых вывод не проходит;\n"
              "- decorative_domains: области, чьи результаты есть в тексте, но выводу не нужны (может быть пусто);\n"
              "- main_domain: одна область, где делается главный шаг.\n"
              "Потом идея: idea — id из каталога или other (тогда коротко опиши её в idea_other); confidence — "
              "насколько ты уверен в идее (0…1).\n"
              "И ещё: thin_wrapper — true, если доказательство по сути одна ссылка на лемму из Mathlib (не из этого "
              "файла), почти равную самой теореме или более общую (имя — в wrapper_lemma); леммы, "
              "объявленные в самом файле, — часть доказательства, а не обёртка.\n")
    return (f"{head}\nТеорема: {r['statement_ru']}\n\nКаталог идей доказательства этой теоремы:\n{cat}\n\n"
            f"Области:\n{dl}\n\nДоказательство:\n```lean\n{code}```\n\n{qs}")


def prep(a) -> int:
    plan = json.loads(Path(a.plan).read_text(encoding="utf-8"))
    items = json.loads(Path(a.items).read_text(encoding="utf-8"))
    out = []
    for it in items:
        src = (Path(a.proj) / it["file"]).read_text(encoding="utf-8")
        code = blind(src, parse_ns(src))
        ids = [i["id"] for i in plan["rows"][it["row"]]["ideas"]]
        sch = schema(plan["domains"].keys(), ids)
        for L in ("L1", "L2"):
            p = prompt(L, it["key"], it["row"], code, plan)
            out.append({"task": "tensor_labels", "id": f"{it['key']}|{L}", "arm": L, "prompt": p, "schema": sch})
            if a.show and a.show == it["key"] and L == "L1":
                print(p)
    Path(a.out).write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in out), encoding="utf-8")
    print(f"заданий: {len(out)} (клеток {len(items)} × 2 постановки)", file=sys.stderr)
    return 0


def collect(a) -> int:
    items, lost = [], []
    for ln in Path(a.export).read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        r = json.loads(ln)
        key, L = r["id"].rsplit("|", 1)
        res = r.get("result")
        if isinstance(res, str):
            try:
                res = json.loads(res)
            except json.JSONDecodeError:
                res = None
        if not isinstance(res, dict):
            lost.append({"key": key, "labeler": L, "error": r.get("error")})
            continue
        items.append(dict(res, key=key, labeler=L))
    Path(a.out).write_text(json.dumps({"items": items, "lost": lost}, ensure_ascii=False, indent=1),
                           encoding="utf-8")
    print(f"ответов: {len(items)}, потеряно: {len(lost)}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prep")
    p.add_argument("--plan", required=True)
    p.add_argument("--proj", required=True)
    p.add_argument("--items", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--show")
    c = sub.add_parser("collect")
    c.add_argument("--export", required=True)
    c.add_argument("--out", required=True)
    a = ap.parse_args()
    return prep(a) if a.cmd == "prep" else collect(a)


if __name__ == "__main__":
    sys.exit(main())
