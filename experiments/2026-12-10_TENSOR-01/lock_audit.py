#!/usr/bin/env python3
"""ТЕНЗОР-01: замок скрытых проверок — аудит транскриптов сессий и git за окно «регистрация → заморозка»
(PREREG §2.5; совет 92, «нужно» 6). Правило: в окне ни одна голова не получает исходник клетки теста и не размечает
клетки теста; разметка — только после заморозки.

Нарушения (счёт механический):
  H — вызов головы командой Bash в основном транскрипте: `python… run_sealed2.py run|probe`, или `claude -p` /
      `claude --print` в начале команды или после ; & | $(;
  P — строка заголовка клетки теста `plan: <id теста>` в начале строки — во входе инструмента, который передаёт текст
      другой модели (Agent, Task, Workflow, SendMessage, send_message, create_session, spawn_task, start_session,
      триггеры, send_later), или в строке транскрипта подголовы (subagents/**, головы workflow тоже там);
  B — там же не меньше двух разных строк исходника клеток теста: строки длиной ≥ 30 знаков, добавленные в git за окно в
      <cells>/<строка теста>/ или лежащие там в рабочих файлах, кроме строк заголовка и строк, которые есть в файлах
      лаборатории до регистрации (probe, cells/InfPrimes, Tensor);
  G — изменение gha_par/*.sh в окне (git) со строкой run_sealed2, `claude -p` или ANTHROPIC_API_KEY.
Кандидаты (выводятся, в счёт не идут; разбор — в отчёте): в Bash — api.anthropic.com, import/from anthropic,
anthropic.Anthropic(; во входах моделей и у подголов — путь `cells/<строка теста>/`.
Покрытие: интервал [первая, последняя запись] каждого основного транскрипта; часть окна вне их объединения — uncovered.
Оговорки: вызов API внутри команды Bash виден только как команда; транскрипты других контейнеров сюда не попадают
(поэтому аудит запускается в конце каждой сессии окна и при заморозке, вывод коммитится).

Запуск: lock_audit.py --since ISO --until ISO --out OUT.json [--root ~/.claude/projects/-home-user-Neu]
        [--repo .] [--plan experiments/2026-12-10_TENSOR-01/plan.json]
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone

EXP = "experiments/2026-12-10_TENSOR-01"
TEST_ROWS = ["Sqrt2", "FermatLittle", "Wilson", "TwoSquares", "CRT", "FTA", "Vandermonde"]
MODEL_TOOL_RE = re.compile(r"^(Agent|Task|Workflow|SendMessage)$|send_message|create_session|spawn_task|start_session"
                           r"|trigger|send_later")
H_RES = [re.compile(r"python3?\s+(?:-\S+\s+)*\S*run_sealed2\.py\s+(?:run|probe)\b"),
         re.compile(r"(?:^|[;&|]\s*|\$\(\s*)claude\s+(?:-p|--print)\b")]
CAND_BASH_RE = re.compile(r"api\.anthropic\.com|\bimport\s+anthropic\b|\bfrom\s+anthropic\s+import\b|anthropic\.Anthropic\(")
G_RE = re.compile(r"run_sealed2|claude\s+(?:-p|--print)\b|ANTHROPIC_API_KEY")
HEADER_KEY_RE = re.compile(r"^[a-z_]+:\s")
MIN_LEN = 30


def ts(s):
    if not s:
        return None
    try:
        t = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def strings(o):
    if isinstance(o, str):
        yield o
    elif isinstance(o, dict):
        for v in o.values():
            yield from strings(v)
    elif isinstance(o, list):
        for v in o:
            yield from strings(v)


def plan_ids(plan_path):
    p = json.load(open(plan_path, encoding="utf-8"))
    ids = set()

    def walk(o):
        if isinstance(o, dict):
            if isinstance(o.get("id"), str) and re.fullmatch(r"[A-Z]\d", o["id"]):
                ids.add(o["id"])
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    for r in TEST_ROWS:
        walk(p["rows"][r])
    return sorted(ids)


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True).stdout


def src_line_ok(s):
    s = s.strip()
    return (len(s) >= MIN_LEN and not HEADER_KEY_RE.match(s)
            and not s.startswith(("import ", "namespace ", "open ", "/-", "-/", "--")))


def test_source_lines(repo, cells, since, until):
    lines = set()
    paths = [f"{cells}/{r}/" for r in TEST_ROWS]
    diff = git(repo, "log", f"--since={since}", f"--until={until}", "-p", "--format=", "--", *paths)
    for ln in diff.splitlines():
        if ln.startswith("+") and not ln.startswith("+++") and src_line_ok(ln[1:]):
            lines.add(ln[1:].strip())
    for r in TEST_ROWS:
        for f in glob.glob(os.path.join(repo, cells, r, "*.lean")):
            for ln in open(f, encoding="utf-8"):
                if src_line_ok(ln):
                    lines.add(ln.strip())
    lab = set()
    lab_dir = os.path.dirname(cells)
    for pat in ("probe/*.lean", "cells/InfPrimes/*.lean", "Tensor/*.lean", "Tensor.lean"):
        for f in glob.glob(os.path.join(repo, lab_dir, pat)):
            lab |= {ln.strip() for ln in open(f, encoding="utf-8")}
    return sorted(lines - lab)


def scan_text(text, plan_re, row_path_re, src_lines):
    hit = {}
    m = plan_re.search(text)
    if m:
        hit["P"] = m.group(0).strip()
    found = [s for s in src_lines if s in text]
    if len(found) >= 2:
        hit["B"] = found[:5]
    if row_path_re.search(text):
        hit["cand_path"] = row_path_re.search(text).group(0)
    return hit


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", required=True)
    ap.add_argument("--until", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--root", default=os.path.expanduser("~/.claude/projects/-home-user-Neu"))
    ap.add_argument("--repo", default=".")
    ap.add_argument("--plan", default=f"{EXP}/plan.json")
    ap.add_argument("--cells", default=f"{EXP}/lean/cells")
    a = ap.parse_args(argv)
    t0, t1 = ts(a.since), ts(a.until)
    if not t0 or not t1 or t0 >= t1:
        print("окно задано неверно")
        return 2
    ids = plan_ids(os.path.join(a.repo, a.plan) if not os.path.isabs(a.plan) else a.plan)
    plan_re = re.compile(r"(?m)^[ \t]*plan:[ \t]*(?:" + "|".join(ids) + r")\b")
    row_path_re = re.compile(r"cells/(?:" + "|".join(TEST_ROWS) + r")/")
    src_lines = test_source_lines(a.repo, a.cells, a.since, a.until)
    viol, cand, spans = [], [], []

    def inwin(t):
        return t is not None and t0 <= t <= t1

    for f in sorted(glob.glob(os.path.join(a.root, "*.jsonl"))):
        first = last = None
        for ln in open(f, encoding="utf-8", errors="replace"):
            try:
                e = json.loads(ln)
            except ValueError:
                continue
            t = ts(e.get("timestamp"))
            if t:
                first = t if first is None or t < first else first
                last = t if last is None or t > last else last
            if not inwin(t) or e.get("type") != "assistant":
                continue
            content = (e.get("message") or {}).get("content")
            for b in content if isinstance(content, list) else []:
                if b.get("type") != "tool_use":
                    continue
                name, inp = b.get("name", ""), b.get("input") or {}
                where = {"file": os.path.basename(f), "time": e.get("timestamp"), "tool": name}
                if name == "Bash":
                    cmd = inp.get("command", "")
                    for r in H_RES:
                        m = r.search(cmd)
                        if m:
                            viol.append(dict(where, kind="H", match=m.group(0)))
                            break
                    m = CAND_BASH_RE.search(cmd)
                    if m:
                        cand.append(dict(where, kind="api_in_bash", match=m.group(0)))
                elif MODEL_TOOL_RE.search(name):
                    text = "\n".join(strings(inp))
                    sp = inp.get("scriptPath") if isinstance(inp, dict) else None
                    if sp and os.path.isfile(sp):
                        text += "\n" + open(sp, encoding="utf-8", errors="replace").read()
                    hit = scan_text(text, plan_re, row_path_re, src_lines)
                    for k in ("P", "B"):
                        if k in hit:
                            viol.append(dict(where, kind=k, match=hit[k]))
                    if "cand_path" in hit:
                        cand.append(dict(where, kind="path_to_model", match=hit["cand_path"]))
        if first:
            spans.append({"file": os.path.basename(f), "first": first.isoformat(), "last": last.isoformat()})

    sub_files = sorted(glob.glob(os.path.join(a.root, "*", "subagents", "**", "*.jsonl"), recursive=True))
    sub_lines = 0
    for f in sub_files:
        for ln in open(f, encoding="utf-8", errors="replace"):
            try:
                e = json.loads(ln)
            except ValueError:
                continue
            if not inwin(ts(e.get("timestamp"))):
                continue
            sub_lines += 1
            hit = scan_text("\n".join(strings(e)), plan_re, row_path_re, src_lines)
            where = {"file": os.path.relpath(f, a.root), "time": e.get("timestamp"), "tool": "subagent"}
            for k in ("P", "B"):
                if k in hit:
                    viol.append(dict(where, kind="S" + k, match=hit[k]))
            if "cand_path" in hit:
                cand.append(dict(where, kind="subagent_path", match=hit["cand_path"]))

    glog = git(a.repo, "log", f"--since={a.since}", f"--until={a.until}", "-p", "--format=@@commit %h %cI", "--",
               "gha_par/")
    commit = None
    for ln in glog.splitlines():
        if ln.startswith("@@commit "):
            commit = ln.split()[1:]
        elif ln.startswith("+") and not ln.startswith("+++") and G_RE.search(ln):
            viol.append({"kind": "G", "commit": commit, "match": ln[1:200]})

    # непокрытые части окна
    iv = sorted((max(ts(s["first"]), t0), min(ts(s["last"]), t1)) for s in spans if ts(s["last"]) >= t0 and ts(s["first"]) <= t1)
    gaps, cur = [], t0
    for s0, s1 in iv:
        if s0 > cur:
            gaps.append([cur.isoformat(), s0.isoformat()])
        cur = max(cur, s1)
    if cur < t1:
        gaps.append([cur.isoformat(), t1.isoformat()])
    counts = {}
    for v in viol:
        counts[v["kind"]] = counts.get(v["kind"], 0) + 1
    out = {"window": [a.since, a.until], "test_rows": TEST_ROWS, "plan_ids": ids,
           "test_source_lines": len(src_lines), "main_transcripts": spans, "subagent_files": len(sub_files),
           "subagent_lines_in_window": sub_lines, "uncovered": gaps,
           "violations": viol, "violation_counts": counts, "n_violations": len(viol), "candidates": cand}
    json.dump(out, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"окно {a.since} — {a.until}: нарушений {len(viol)} {counts}, кандидатов {len(cand)}, "
          f"строк исходника теста {len(src_lines)}, непокрыто {len(gaps)} интервал(ов)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
