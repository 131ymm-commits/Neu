"""Чтение чистого прогона по правилам PLAN.md (дополнение «договоры доказывает сам Rattle»).
Запуск: python3 -B run/read_contracts.py ПАПКА — берёт записи run/contracts.sh, пишет ПАПКА/contracts.json и печатает его."""
import json, re, subprocess, sys
from pathlib import Path

PROOF = {"RattleContracts": "договоры", "RattleTheorem": "теорема", "RattleTyping": "типы", "RattleVerdict": "вердикт"}
IDS, BYTES, MANIFEST = "//neu/base/ids:ids", "//neu/base/bytes:bytes", "//neu/libraries/manifest:manifest"
PROGRAMS = {"vector": 40, "anim": 7}
SWAPS = ["vectorcraft", "anicraft", "back"]
NUMBERS = ["numbers-light-u32_at", "numbers-any-le_u16", "numbers-pdf-u16_at"]
NAMES = ["names-v_id-valid_id", "names-a_id-valid_id"]

def program(name):
    return f"//neu/programs/{name}:{name}"

def rows(path):
    return [line.split("\t") for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []

def steps(folder, name):
    """Шаги доказательства, которые в этой сборке действительно шли: (цель, шаг). У куска X есть ещё цель X.tests — он же со своими проверками."""
    return {(target, step) for target, step in rows(folder / f"steps_{name}.tsv") if step in PROOF}

def refusal(folder, name):
    """Недоказанные цели, которые назвал отказ: функция → цели. Отказ без цели (опечатка, незнакомое имя) даёт пустой ответ."""
    path = folder / f"said_{name}.txt"
    named, function = {}, None
    for line in path.read_text(encoding="utf-8").splitlines() if path.exists() else []:
        if found := re.match(r"error: `([^`]+)` has goals that (?:its tactic doesn't prove|proofs/ doesn't answer)", line):
            function = found[1]; named[function] = []
        elif line.startswith("error"):
            function = None
        elif function and (found := re.match(r"\s+goal ([^ ,:]+)(?:, line \d+)? : (.*)", line)):
            named[function].append(f"{found[1]}: {found[2]}")
    return {function: goals for function, goals in named.items() if goals}

def hopeless(goal):
    """Цель «число меньше самого себя»: за круг в цикле ничего не меняется, и никакая мера не докажет, что он кончится."""
    body = goal.split(": ", 1)[-1]; half = (len(body) - 3) // 2
    return body[half:half + 3] == " < " and body[:half] == body[half + 3:]

def text_of(folder, path):
    """Текст, который собирал прогон: из коммита, названного в его журнале. У репетиции журнала нет — тогда из рабочей папки."""
    here = Path(__file__).resolve().parent.parent
    log = (folder / "log.txt").read_text(encoding="utf-8", errors="replace") if (folder / "log.txt").exists() else ""
    if commits := re.findall(r"^тексты: коммит ([0-9a-f]{40})$", log, re.M):
        return subprocess.run(["git", "-C", str(here), "show", f"{commits[-1]}:./{path}"], capture_output=True, text=True, check=True).stdout
    return (here / path).read_text(encoding="utf-8")

def read(folder):
    built = {name: {"код": int(code), "секунд": int(seconds)} for name, code, seconds, _ in rows(folder / "contracts.tsv")}
    answers = {(name, p): {"ответ": int(answer), "байт": int(size), "отпечаток": mark} for name, p, answer, size, mark in rows(folder / "answers.tsv")}
    passed = lambda name: built.get(name, {}).get("код") == 0
    refused = lambda name: name in built and built[name]["код"] != 0
    asked = (folder / "axioms.txt").read_text(encoding="utf-8").strip() if (folder / "axioms.txt").exists() else "нет записи"

    def proved(name, crates, programs=()):
        """Сборка прошла, и нужные теоремы и вердикты проверялись в ней самой, а не взяты готовыми."""
        went = steps(folder, name)
        return passed(name) and all((crate, "RattleTheorem") in went for crate in crates) and all((program(p), "RattleVerdict") in went for p in programs)

    def right(name):
        return all(answers.get((name, p), {}).get("ответ") == number for p, number in PROGRAMS.items())

    def above(name):
        """Что перепроверялось сверх куска ids и вердикта программ."""
        return sorted(f"{target} — {PROOF[step]}" for target, step in steps(folder, name)
                      if target.removesuffix(".tests") != IDS and (target, step) not in {(program(p), "RattleVerdict") for p in PROGRAMS})

    no_axioms = asked == ""                       # с аксиомой ничего не доказано: правило плана — «без ошибки и не назвала аксиом»
    core = proved("core", ["//library/core:core"])
    swaps = {name: {**built.get(name, {}), "доказано": proved(name, [IDS], PROGRAMS), "перепроверено сверх ids и вердикта": above(name)} for name in SWAPS}
    seen = above("contract")
    control = passed("contract") and {f"{MANIFEST} — теорема", *(f"{program(p)} — теорема" for p in PROGRAMS)} <= set(seen)
    bodies = {"таблица": proved("table", [BYTES, IDS, MANIFEST, *map(program, PROGRAMS)], PROGRAMS) and right("table"),
              "сравнения": swaps["vectorcraft"]["доказано"] and right("vectorcraft"),
              "знаки в строке": swaps["anicraft"]["доказано"] and right("anicraft")}
    bodies = {name: ok and no_axioms for name, ok in bodies.items()}
    broken = {name: {"отказ": refused(name), "цели": refusal(folder, name)} for name in ["broken", "wrong41", "off_by_one", "dialect"]}
    caught = {name: it["отказ"] and bool(it["цели"]) for name, it in broken.items()}
    # настоящий текст: на диалекте Rust три функции о числах, обе проверки имени там обязаны остаться без доказательства
    # засчитываются только успешной сборкой: отказ мог не дойти до остальных функций и потому их не назвать
    clones = proved("clones", ["//neu/clones:clones"]) and no_axioms
    in_rust = [*(NUMBERS if clones else []), *(NAMES if proved("dialect", ["//neu/clones_rust:clones_rust"]) and no_axioms else [])]
    in_own = NAMES if clones else []
    # вторая половина договора: порченая u32_at обязана получить отказ именно за это — среди целей есть «когда ей можно
    # падать» или невыполнимая «цикл убывает» (без меры отвергнут и безвредный цикл), — а без строки #![total] пройти
    halves = {word: {"отвергнута": refused(name) and any(reason(goal) for goal in refusal(folder, name).get("numbers-light-u32_at", [])),
                     "без #![total] прошла": proved(f"{name}_half", [f"//neu/clones_{name}_half:clones"]),
                     "что назвал отказ": refusal(folder, name)}
              for word, name, reason in [("падает", "falls", lambda goal: "-panics_only_if" in goal), ("зависает", "spins", lambda goal: "-smaller: " in goal and hopeless(goal))]}
    asks_total = all("#![total]" in text_of(folder, path).splitlines() for path in ["clones/src/lib.rt", "programs/texts/src/main.rt"])
    chimera = clones and proved("texts", [program("texts")], ["texts"]) and answers.get(("texts", "texts"), {}).get("ответ") == 47
    return {
        "сборки": built,
        "ответы": {f"{name}/{p}": it for (name, p), it in answers.items()},
        "аксиом не просили": no_axioms, "просьбы об аксиомах": asked,
        "1. цепь замкнута": core and bodies["таблица"] and no_axioms,
        "2. тела ids доказаны по одному договору": bodies,
        "2. замены": swaps,
        "2. замена не трогает остальных": all(it["доказано"] and not it["перепроверено сверх ids и вердикта"] for it in swaps.values()) if control else "мера не годится: контроль не сработал",
        "2. контроль: сменился договор": {"сработал": control, "перепроверено": seen, **built.get("contract", {})},
        "3. порча поймана": {"ids с «+»": caught["broken"], "обещание 41": caught["wrong41"], "† ошибка на единицу в bytes": caught["off_by_one"]},
        "3. что назвал отказ": {name: it["цели"] for name, it in broken.items()},
        "4. настоящий текст, диалект Rust": f"доказано {len(in_rust)} из 5", "4. какие": in_rust,
        "4. † имена на своём диалекте": f"доказано {len(in_own)} из 2",
        "4. что назвал отказ": refusal(folder, "clones"),
        "4. † дословно в исходниках клонов": f"{sum(': дословно' in line for line, *_ in rows(folder / 'source.txt'))} из 5",
        "4. † контроль: на диалекте Rust имена отвергнуты": caught["dialect"] and set(NAMES) <= set(broken["dialect"]["цели"]),
        "4. † программа texts доказана и отвечает 47": chimera,
        "4. † договор полный: не падает и заканчивается": chimera and asks_total and all(it["отвергнута"] and it["без #![total] прошла"] for it in halves.values()),
        "4. † контроль полного договора": halves,
        "секунд всего": sum(it["секунд"] for it in built.values()),
    }

if __name__ == "__main__":
    folder = Path(sys.argv[1])
    answer = read(folder)
    for extra in ["price.json"]:
        if (folder / extra).exists():
            answer["5. цена"] = json.loads((folder / extra).read_text(encoding="utf-8"))
    text = json.dumps(answer, ensure_ascii=False, indent=1)
    (folder / "contracts.json").write_text(text + "\n", encoding="utf-8")
    print(text)
