"""Нарочные порчи среды. Каждая — одна правка в копии кода, которая ломает одно обещание; собственные проверки обязаны её
поймать. Рядом контроль: копия без порчи проходит. Обещание, у которого здесь нет своей порчи, проверенным не считается.
python3 uia/harm.py [СКОЛЬКО_РАЗОМ [СЛОВО]]; со словом — только порчи, где оно есть. Собранные зависимости берёт из CARGO_TARGET_DIR. Падает, если порча выжила, если проверка
висит дольше четырёх минут или если портить нечего: строка нашлась не ровно один раз."""
import os, shutil, signal, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
CODE = Path(__file__).resolve().parent / "store"
STORE, MIND, FORMS, CODEC = "src/store.rs", "src/mind.rs", "src/forms.rs", "src/codec.rs"
HARMS = {  # что портится: (файл, было, стало, набор проверок)
    # сохранность: запреты кладовщика и контрольная сумма
    "переводит страницу без сверки": (STORE, ".filter(|&(i, l)| self.env.same(i as usize, l))", "", "store"),
    "освобождает занятое": (STORE, " && !s.env.used(|l| l.pack == p)", "", "store"),
    "выбивает опору, когда убирает копии": (STORE, " && !s.leaned_on(p)", "", "store"),
    "выбивает опору, когда подметает": (STORE, "            kept.extend(bases);\n", "            let _ = bases;\n", "store"),
    "пишет поверх живого": (STORE, "let end = Mutex::new(s.end);", "let end = Mutex::new(s.end / 2);", "store"),
    "возвращает диску лишнее": (STORE, "a as i64, (b - a) as i64); } }", "a as i64, (b - a) as i64 + 4096); } }", "store"),
    "не сверяет контрольную сумму": (STORE, "        if sum(&y) != s.sum { return None }\n", "", "store"),
    # архиватор и обратный ход преобразований
    "архиватор теряет байты": (CODEC, "out.truncate(at);", "out.truncate(at - 3);", "store"),
    "обратный ход вызовов врёт": (FORMS, "else if v < 0 && v >= -at { v + SPAN } else { v };", "else { v };", "forms"),
    "обратный ход разностей врёт": (FORMS, "if there { now.wrapping_sub(guess) } else { now.wrapping_add(guess) }", "now.wrapping_sub(guess)", "forms"),
    # ранняя отдача и стол
    "отдаёт недоделанное": (FORMS, "if i + 5 <= end { return i.min(x.len()) }", "if i + 5 <= end { return x.len() }", "forms"),
    "ждёт всю упаковку": (STORE, "while given < done && (given + PART <= done || done == len) {", "while given < done && done == len {", "store"),
    "поднимает чужой слепок": (STORE, "std::thread::spawn(move || me.work(&p, &l));", "std::thread::spawn(move || { let _ = &l; me.lift(&p) });", "store"),
    # глубина и сбор нужного вместе
    "чтение не сбрасывает срок глубины": (MIND, "    if !program { let pages = shared.read().pages_of(&touched); stir(shared, &pages, now / DAY)? }\n", "", "store"),
    "уводит в глубину нужное запуску": (MIND, "ripe(i) && !needed.contains(i)", "ripe(i)", "store"),
    "пробует глубину снова и снова": (MIND, "((day, day + NEVER), packs[..jobs.len()].to_vec())", "((day, day), packs[..jobs.len()].to_vec())", "store"),
    "не считает, окупится ли глубина": (MIND, "let days = longer.checked_div(back).unwrap_or(NEVER).min(NEVER);", "let days = longer.checked_div(back).unwrap_or(NEVER).min(0);", "store"),
    "оставляет глубину, даже если места не прибавилось": (MIND, "    }, |new| new < back)?;", "    }, |new| new < back + (1 << 40))?;", "store"),
    "не собирает нужное вместе": (MIND, "        if lifted < 2 * pages.len() || lifted <= 4 * taste.pack { return Ok(false) }", "        if lifted < 1 << 30 { return Ok(false) }", "store"),
}


def run(command, limit, **more):
    """Ответ, вывод; None вместо ответа — не уложился в срок. Убивает и то, что команда запустила сама."""
    p = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True, **more)
    try: return (lambda out: (p.returncode, out))(p.communicate(timeout=limit)[0])
    except subprocess.TimeoutExpired: os.killpg(p.pid, signal.SIGKILL); return None, p.communicate()[0]


def check(name, harm):
    began = time.time()
    with tempfile.TemporaryDirectory(prefix="uia-harm-") as d:
        code, built = Path(d) / "store", Path(d) / "target"
        shutil.copytree(CODE, code)
        ready = os.environ.get("CARGO_TARGET_DIR")
        if ready and Path(ready).is_dir(): shutil.copytree(ready, built, symlinks=True)
        if harm:
            file, was, now, suites = harm; s = (code / file).read_text()
            if s.count(was) != 1: return name, False, f"портить нечего: строка встретилась {s.count(was)} раз"
            (code / file).write_text(s.replace(was, now)); suites = [suites]
        else: suites = ["forms", "store"]
        env = {**os.environ, "CARGO_TARGET_DIR": str(built), "TMPDIR": d}
        end, out = run(["cargo", "build", "--release", "--tests"], 900, cwd=code, env=env)
        if end != 0: return name, False, "не собралось: " + out[-300:]
        text, end = "", 0
        for suite in suites:
            one, out = run(["cargo", "test", "--release", "--test", suite], 240, cwd=code, env=env)
            if one is None: return name, False, f"{suite}: проверка висит"
            text, end = text + out, end or one
        failed = sorted({line.split()[1] for line in text.split("\n") if line.startswith("test ") and line.endswith("FAILED") and "result" not in line})
    fine = bool(failed) if harm else end == 0 and not failed
    return name, fine, (", ".join(failed) or "ни одна проверка не упала") + f"; {time.time() - began:.0f} с"


TODAY = {k: v for k, v in HARMS.items() if not sys.argv[2:] or sys.argv[2] in k}
with ThreadPoolExecutor(int(sys.argv[1]) if len(sys.argv) > 1 else 2) as pool:
    bad = 0
    for name, fine, why in pool.map(lambda x: check(*x), [("без порчи", None), *TODAY.items()]):
        bad += not fine
        print(("ПОЙМАНА  " if fine else "ВЫЖИЛА   ") + name if name != "без порчи" else ("ПРОХОДИТ " if fine else "НЕ ИДЁТ  ") + name, "—", why, flush=True)
print(f"порч {len(TODAY)}, не поймано {bad}" if bad else f"порч {len(TODAY)}, пойманы все")
sys.exit(bool(bad))
