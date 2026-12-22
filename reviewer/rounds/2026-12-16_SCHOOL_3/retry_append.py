"""SCHOOL р3: повтор учебного дня под тем же именем после частичного прогона (CLAUDE.md: «повтор — после коммита результатов»).
Шаблон дня (school_day.sh, стр. 37–44) копирует в $ST только state.npz и meta.json, а $ST/log.jsonl удаляет лишь в конце (стр. 44);
noah.py пишет журнал дописыванием (open(logp, "a")). Если прошлый прогон упал после начала жизни (жизнь, сводка, печать), его
$ST/log.jsonl закоммичен шагом «Коммит результатов» и при повторе остаётся: журнал дня = старые строки + новые.
Стенд: код из коммита предмета, состояние конца дня 2, в $ST — 3 строки «упавшего» прогона; жизнь 2 дня при KID_DAY 64 (8 шагов,
проверка кода); затем строка days.txt шаблона и поля сводки, которые читают журнал (days, unlocks, last_stage, curve)."""
import gzip, json, os, shutil, subprocess, sys
REPO = "/home/user/Neu"; COMMIT = "34196400b6a8492eec24614ae4abcb5555803ad6"; HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.join(HERE, "_tmp", "retry"); shutil.rmtree(W, ignore_errors=True); os.makedirs(os.path.join(W, "kid"))
for f in ("kid/noah.py", "kid/kid2.py", "kid/gru.py", "kid/dup.py", "kid/subjects.py", "kid/school_read.py", "docs/school/jobs/school_day.sh"):
    os.makedirs(os.path.dirname(os.path.join(W, f)), exist_ok=True)
    open(os.path.join(W, f), "w").write(subprocess.run(["git", "--no-optional-locks", "-C", REPO, "show", f"{COMMIT}:{f}"], check=True, capture_output=True, text=True).stdout)
OUT = os.path.join(W, "gha_out", "school_d04"); ST = os.path.join(OUT, "state"); PREV = os.path.join(REPO, "gha_out", "school_d02", "state")
os.makedirs(ST)
# след «упавшего» прогона того же имени: 3 строки журнала в $ST (берутся из журнала дня 2 — дни 6290–6292)
old = gzip.open(os.path.join(REPO, "gha_out", "school_d02", "log.jsonl.gz"), "rt").read().split("\n")[:3]
open(os.path.join(ST, "log.jsonl"), "w").write("\n".join(old) + "\n")
# строки шаблона 37 и 39 (cp и жизнь), как в задании
for fn in ("state.npz", "meta.json"): shutil.copy(os.path.join(PREV, fn), ST)
env = {k: v for k, v in os.environ.items() if not k.startswith(("NOAH_", "KID_"))}
env.update(KID_CELL="gru", KID_LEN="7", KID_ORDER="msb", KID_DREAMFRESH="1", KID_EMA="0.999", KID_TASKS="matmul", KID_GROW="24", KID_DAY="64",
           NOAH_SUBJ="1", NOAH_GROWS="29:30", NOAH_FINAL="subject", OMP_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1", TMPDIR=os.path.join(HERE, "_tmp"))
r = subprocess.run([sys.executable, "noah.py", "2", OUT, ST, "1e9"], cwd=os.path.join(W, "kid"), env=env, capture_output=True, text=True, timeout=600)
L = [json.loads(x) for x in open(os.path.join(OUT, "log.jsonl"))]
tpl = open(os.path.join(W, "docs/school/jobs/school_day.sh")).read().split("\n")
line = [x for x in tpl if x.startswith("n=") and "days.txt" in x][0].replace("__MIN__", "155")
rd = subprocess.run(["bash", "-c", f"set -euo pipefail; OUT={OUT}; {line}"], capture_output=True, text=True)
# поля сводки, которые идут от журнала (без мер: summary зовёт measure — здесь только журнальные функции модуля)
sys.path.insert(0, os.path.join(W, "kid")); os.environ.update({k: v for k, v in env.items() if k.startswith(("KID_", "NOAH_"))})
import school_read as SR  # noqa: E402
days = [x["day"] for x in L]
res = {"noah_rc": r.returncode, "log_lines": len(L), "days": days, "duplicates_or_gaps": days != list(range(days[0], days[0] + len(days))),
       "days_txt": open(os.path.join(OUT, "days.txt")).read().strip() if rd.returncode == 0 else rd.stderr[-300:],
       "summary_days_field": [L[0]["day"], L[-1]["day"]], "curve_days": [c["day"] for c in SR.curve(L, SR.SUBJ_CODES[1])],
       "last_stage_today": {"first_day": [x["day"] for x in L if x["stage"] == SR.K.F - 1][0], "days": sum(x["stage"] == SR.K.F - 1 for x in L)}}
json.dump(res, open(os.path.join(HERE, "retry_append.json"), "w"), ensure_ascii=False, indent=1); print(json.dumps(res, ensure_ascii=False, indent=1))
shutil.rmtree(W, ignore_errors=True)
