"""Крайние случаи для чтения чистого прогона, на выдуманных записях. Запуск: python3 -B run/test_read_contracts.py"""
import sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from read_contracts import read

B, I, M, V, A, T, C = ("//neu/base/bytes:bytes", "//neu/base/ids:ids", "//neu/libraries/manifest:manifest", "//neu/programs/vector:vector",
                       "//neu/programs/anim:anim", "//neu/programs/texts:texts", "//neu/clones:clones")
library = lambda c: [(c, "RattleContracts"), (c, "RattleTheorem"), (c, "RattleTyping"), (c + ".tests", "RattleTheorem"), (c, "RattleBodies")]
main = lambda c: [(c, "RattleTheorem"), (c + ".tests", "RattleTheorem"), (c, "RattleVerdict"), (c, "RattlePublish")]
verdicts = [(V, "RattleVerdict"), (A, "RattleVerdict")]
goal = lambda *functions: "".join(f"error: `{f}` has goals that its tactic doesn't prove\n --> x.rt:1:1\n    given loop-b : x\n    goal returns, line 9 : ⟦a ≡ b⟧\n\n" for f in functions) + "found 1 error\n"

def world():
    """Всё вышло так, как обещает план."""
    w = {"steps": {"core": library("//library/core:core"), "table": sum(map(library, [B, I, M]), []) + main(V) + main(A),
                   "vectorcraft": library(I) + verdicts, "anicraft": library(I) + verdicts, "back": library(I) + verdicts,
                   "contract": library(I) + library(M) + main(V) + main(A), "clones": library(C), "texts": main(T)},
         "code": dict.fromkeys(["core", "table", "vectorcraft", "anicraft", "back", "contract", "clones", "texts"], 0) | dict.fromkeys(["broken", "wrong41", "off_by_one", "dialect"], 1),
         "said": {"broken": goal("valid_id"), "wrong41": goal("main"), "off_by_one": goal("number_at"), "dialect": goal("names-v_id-valid_id", "names-a_id-valid_id")},
         "answers": {(n, p): v for n in ["table", "vectorcraft", "anicraft"] for p, v in [("vector", 40), ("anim", 7)]} | {("texts", "texts"): 47}, "axioms": ""}
    return w

def ask(w):
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / "contracts.tsv").write_text("".join(f"{n}\t{c}\t5\tx\n" for n, c in w["code"].items()))
        (d / "answers.tsv").write_text("".join(f"{n}\t{p}\t{v}\t100\tabc\n" for (n, p), v in w["answers"].items()))
        for n, s in w["steps"].items(): (d / f"steps_{n}.tsv").write_text("".join(f"{t}\t{m}\n" for t, m in s))
        for n, s in w["said"].items(): (d / f"said_{n}.txt").write_text(s)
        (d / "axioms.txt").write_text(w["axioms"])
        return read(d)

def case(name, change, **want):
    w = world(); change(w); got = ask(w)
    for key, value in want.items():
        key = next(k for k in got if k.startswith(KEYS[key]))
        assert got[key] == value, (name, key, got[key], value)
    print("верно:", name)

KEYS = {"closed": "1. ", "bodies": "2. тела", "quiet": "2. замена не", "caught": "3. порча", "rust": "4. настоящий", "own": "4. † имена", "control": "4. † контроль", "texts": "4. † программа"}
yes3, all3 = {"таблица": True, "сравнения": True, "знаки в строке": True}, {"ids с «+»": True, "обещание 41": True, "† ошибка на единицу в bytes": True}
case("всё вышло", lambda w: None, closed=True, bodies=yes3, quiet=True, caught=all3, rust="доказано 3 из 5", own="доказано 2 из 2", control=True, texts=True)
case("замена задела библиотеку", lambda w: w["steps"]["anicraft"].append((M, "RattleTheorem")), quiet=False, bodies=yes3)
case("замена задела теорему программы", lambda w: w["steps"]["back"].append((V, "RattleTheorem")), quiet=False)
case("мера слепа: договор сменился, а сверх ids ничего", lambda w: w["steps"].update(contract=library(I) + verdicts), quiet="мера не годится: контроль не сработал")
case("после смены договора сборка упала", lambda w: w["code"].update(contract=1), quiet="мера не годится: контроль не сработал")
case("отказ из-за опечатки", lambda w: w["said"].update(broken="error: `foo` is not in scope\n    goal returns, line 9 : x\nfound 1 error\n"), caught=all3 | {"ids с «+»": False})
case("порча прошла", lambda w: w["code"].update(wrong41=0), caught=all3 | {"обещание 41": False})
case("просили аксиому", lambda w: w.update(axioms="1 --axiom Prim.Axiom.lem"), closed=False, texts=False)
case("ответ не тот", lambda w: w["answers"].update({("table", "vector"): 0}), closed=False, bodies=yes3 | {"таблица": False})
case("теорему взяли готовой", lambda w: w["steps"]["table"].remove((B, "RattleTheorem")), closed=False)
case("библиотека языка не проверялась", lambda w: w["steps"].update(core=[]), closed=False)
case("одно число не доказано", lambda w: (w["code"].update(clones=1, texts=1), w["said"].update(clones=goal("numbers-any-le_u16"))), rust="доказано 2 из 5", own="доказано 2 из 2", texts=False)
case("клоны упали на опечатке", lambda w: (w["code"].update(clones=1, texts=1), w["said"].update(clones="error: `foo` is not in scope\n")), rust="доказано 0 из 5", own="доказано 0 из 2")
case("диалект Rust вдруг прошёл", lambda w: w["code"].update(dialect=0), rust="доказано 5 из 5", control=False)
case("диалект упал на опечатке", lambda w: w["said"].update(dialect="error: x\n"), rust="доказано 3 из 5", control=False)
case("texts ответила не то", lambda w: w["answers"].update({("texts", "texts"): 0}), texts=False, rust="доказано 3 из 5")
with tempfile.TemporaryDirectory() as d:
    got = read(Path(d))
    assert got["1. цепь замкнута"] is False and got["4. настоящий текст, диалект Rust"] == "доказано 0 из 5" and not any(got["3. порча поймана"].values())
print("верно: записей нет — ничего не доказано")
