"""Нарочные порчи среды. Каждая — одна правка в копии кода, которая ломает одно обещание; собственные проверки обязаны её
поймать. Рядом контроль: копия без порчи проходит. Обещание, у которого здесь нет своей порчи, проверенным не считается.
python3 uia/harm.py [СКОЛЬКО_РАЗОМ [ШАБЛОН [ДОЛЯ]]]; с шаблоном (регулярное выражение) — только порчи, где он есть; доля
«2/3» — каждая третья, начиная со второй: так три машины делят работу. Собранные зависимости берёт из CARGO_TARGET_DIR.
Поймана — значит, хотя бы одна проверка упала сама; зависнуть мало. На набор проверок — четыре минуты. Сценарий падает, если
порча выжила или если портить нечего: строка нашлась не ровно один раз."""
import os, re, shutil, signal, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
CODE = Path(__file__).resolve().parent / "store"
STORE, MIND, FORMS, CODEC, MAIN = "src/store.rs", "src/mind.rs", "src/forms.rs", "src/codec.rs", "src/main.rs"
HARMS = {  # что портится: (файл, было, стало, набор проверок)
    # сохранность: запреты кладовщика и контрольная сумма
    "переводит страницу без сверки": (STORE, ".filter(|&(i, l)| self.env.same(i as usize, l))", "", "store"),
    "освобождает занятое": (STORE, " && !s.env.used(|l| l.pack == p)", "", "store"),
    "выбивает опору, когда убирает копии": (STORE, " && !s.leaned_on(p)", "", "store"),
    "выбивает опору, когда подметает": (STORE, "            kept.extend(bases);\n", "            let _ = bases;\n", "store"),
    "пишет поверх живого": (STORE, "let end = Mutex::new(s.end);", "let end = Mutex::new(s.end / 2);", "store"),
    "возвращает диску лишнее": (STORE, "a as i64, (b - a) as i64); } }", "a as i64, (b - a) as i64 + 4096); } }", "store"),
    "подметает место, которое ещё читают": (STORE, "flatten().chain(&held).map(", "flatten().map(", "store"),
    "не сверяет контрольную сумму": (STORE, "        if sum(&y) != s.sum { return None }\n", "", "store"),
    # архиватор и обратный ход преобразований
    "архиватор теряет байты": (CODEC, "out.truncate(at);", "out.truncate(at - 3);", "store"),
    "обратный ход вызовов врёт": (FORMS, "else if v < 0 && v >= -at { v + SPAN } else { v };", "else { v };", "forms"),
    "обратный ход разностей врёт": (FORMS, "if there { now.wrapping_sub(guess) } else { now.wrapping_add(guess) }", "now.wrapping_sub(guess)", "forms"),
    # ранняя отдача и стол
    "отдаёт недоделанное": (FORMS, "if i + 5 <= end { return i.min(x.len()) }", "if i + 5 <= end { return x.len() }", "forms"),
    "ждёт всю упаковку": (STORE, "while given < done && (given + PART <= done || done == len) {", "while given < done && done == len {", "store"),
    "поднимает чужой слепок": (STORE, "std::thread::spawn(move || me.work(&p, &l));", "std::thread::spawn(move || { let _ = &l; me.lift(&p) });", "store"),
    "дневной порядок сметает со стола то, что читают": (MIND, "if idle { shared.desk().clear() }", "shared.desk().clear();", "store"),
    "урок сметает со стола то, что читают": (STORE, "let desk = self.desk().spare();\n", "let desk = self.desk();\n        desk.clear();\n", "store"),
    # глубина и сбор нужного вместе
    "чтение не сбрасывает срок глубины": (MIND, "    if !program { let pages = shared.read().pages_of(&touched); stir(shared, &pages, now / DAY)? }\n", "", "store"),
    "уводит в глубину нужное запуску": (MIND, "ripe(i) && !needed.contains(i)", "ripe(i)", "store"),
    "пробует глубину снова и снова": (MIND, "((day, day + NEVER), packs[..jobs.len()].to_vec())", "((day, day), packs[..jobs.len()].to_vec())", "store"),
    "не считает, окупится ли глубина": (MIND, "let days = longer.checked_div(back).unwrap_or(NEVER).min(NEVER);", "let days = longer.checked_div(back).unwrap_or(NEVER).min(0);", "store"),
    "оставляет глубину, даже если места не прибавилось": (MIND, "    }, |new| new < back)?;", "    }, |new| new < back + (1 << 40))?;", "store"),
    "не собирает нужное вместе": (MIND, "(lifted < 2 * pages.len() || lifted <= 4 * taste.pack) && ", "(lifted < 2 * pages.len() || true) && ", "store"),
    "каждую ночь возвращает прочее из глубины": (MIND, "ours.len() as u64 <= g.count || gathered(", "gathered(", "store"),
    # страница программы лежит один раз
    "не переселяет нужное в быстрый дом": (MIND, "let go = if g.step == READY { far } else", "let go = if g.step == READY { vec![] } else", "store"),
    "оставляет нужное программе в глубине": (MIND, "{ near } else { ours.clone() };", "{ near } else { near };", "store"),
    "терпит в глубине малое из большого": (MIND, " && !(program && sizes.iter().any(|&n| n > taste.pack))", " && (program || !program)", "store"),
    "сравнивает цены разного числа страниц": (MIND, "fn each(x: u64, pages: usize) -> u64 { x * 1000 / pages.max(1) as u64 }", "fn each(x: u64, _: usize) -> u64 { x }", "store"),
    "верит цене горстки страниц": (MIND, "if n as u64 > 2 * g.count {", "if n > 0 && g.count == 0 {", "store"),
    "меняет верную цену на цену горстки": (MIND, "if 2 * n as u64 >= g.count { g.place", "if n > 0 { g.place", "store"),
    "общее достаётся не тому, кем пользуются": (MIND, "u64::MAX - g.last, id)", "g.last, id)", "store"),
    "оставляет и быстрый дом, и копии": (MIND, "    if !moved && old.is_empty() && g.step == was { return Ok(false) }\n    shared.note(Note::Group(id, g))?;\n    shared.retire(&old)?;\n", "    if !moved && old.is_empty() && g.step == was { return Ok(false) }\n    shared.note(Note::Group(id, g))?;\n", "store"),
    "соседи отнимают общее друг у друга": (MIND, ".into_iter().filter(|i| owner.get(i) == Some(&id)).collect::<Vec<u32>>()", ".into_iter().filter(|_| owner.len() > 0).collect::<Vec<u32>>()", "store"),
    "днём забывает о быстром доме": (MIND, "if step == g.step || (step != READY && g.packs.is_empty()) { return Ok(false) }", "if step == g.step { return Ok(false) }", "store"),
    "судит о диске по одному чтению": (STORE, "(0..3).map(|_| self.rig.read()", "(0..1).map(|_| self.rig.read()", "store"),
    "оставляет недописанное на полном диске": (STORE, "if !matches!(laid, Ok(Some(_))) { let s = self.read(); s.file.set_len(s.end)? }", "", "store"),
    "ночью занимает последнее место": (MIND, "let idle = idle && roomy(shared)?;", "", "store"),
    "забывает, сколько страниц упаковка уже потеряла": (MIND, "let mut gone: HashMap<u32, usize> = packs.iter().map(|p| (p.id, p.spec.pages as usize)).collect();", "let mut gone: HashMap<u32, usize> = packs.iter().map(|p| (p.id, s.home.iter().flatten().filter(|l| l.pack == p.id).count())).collect();", "store"),
    "заводит пустое хранилище там, где его нет": (MAIN, 'if a[0] == "pack" || Path::new(dir).join("log").exists()', "if true", "store"),
    "в глубине разлучает соседей по папке": (MIND, "let small = len * 4 <= taste.pack;", "let small = len > taste.pack * 4096;", "store"),
    "сверяет переезд, не глядя, что влезает на стол": (STORE, "let n = load / half;", "let n = 0 * (load / half);", "store"),
    "не открывается, когда хвост журнала отложить некуда": (STORE, 'if let Err(e) = aside { eprintln!("хвост журнала, байт: {}, отброшен без копии: {e}", text.len() - good) }', "aside?;", "store"),
    "отрезает хвост журнала, не отложив": (STORE, 'let aside = OpenOptions::new().append(true).create(true).open(dir.join("log.torn")).and_then(|mut f| f.write_all(&text[good..]));', "let aside: io::Result<()> = Ok(());", "store"),
    "журнал не записался — и освобождённого не возвращает": (STORE, "        let noted = self.commit(&mut log, idle);\n", "        self.commit(&mut log, idle)?;\n        let noted = Ok(());\n", "store"),
    "не открывается, когда подмести не вышло": (STORE, "let _ = shared.sweep();", "shared.sweep()?;", "store"),
    "возвращает огрызки между освобождёнными только со второго раза": (STORE, "        let noted = self.commit(&mut log, idle);\n", "        let still: Vec<Arc<Pack>> = self.read().env.cells.info.iter().flatten().cloned().collect();\n        let noted = self.commit(&mut log, idle);\n        let _ = &still;\n", "store"),
    "одна неудача держит место соседей": (MIND, "Err(e) => done = done.and(Err(e)),", "Err(e) => { if id < u32::MAX { return Err(e) } done = done.and(Err(e)) }", "store"),
    "думает, что места всегда довольно": (STORE, "        v.f_bavail * v.f_frsize\n", "        u64::MAX\n", "store"),
    "оставляет ничью копию навсегда": (MIND, "if idle { strays(shared)? } else { 0 }", "0", "store"),
    "сносит дом, пока читают копию": (STORE, "!homes.contains(&p) && ", "", "store"),
    "переезд дома отнимает копию": (STORE, "if !home || self.home[i as usize] == Some(l) || !self.copies.contains_key(&i) { self.env.table[i as usize] = Entry::At(l) }", "self.env.table[i as usize] = Entry::At(l);", "store"),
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
            for t in (code / "tests").glob("*.rs"): t.touch()          # проверки собрать заново: в готовые вписан путь к неиспорченной программе, а испорчена бывает одна она
        else: suites = ["forms", "store"]
        env = {**os.environ, "CARGO_TARGET_DIR": str(built), "TMPDIR": d}
        end, out = run(["cargo", "build", "--release", "--tests"], 900, cwd=code, env=env)
        if end != 0: return name, False, "не собралось: " + out[-300:]
        text, end, stuck = "", 0, ""
        for suite in suites:
            one, out = run(["cargo", "test", "--release", "--test", suite], 240, cwd=code, env=env)
            if one is None: stuck = f"; в {suite} что-то висит"          # поймана, только если до срока другая проверка упала сама
            text, end = text + out, end or one or bool(stuck)
        failed = sorted({line.split()[1] for line in text.split("\n") if line.startswith("test ") and line.endswith("FAILED") and "result" not in line})
    fine = bool(failed) if harm else end == 0 and not failed
    cry = "" if harm or fine else "; " + " | ".join(text[text.find("panicked"):][:600].split("\n")[:6])          # контроль упал: чем именно
    return name, fine, (", ".join(failed) or "ни одна проверка не упала") + stuck + f"; {time.time() - began:.0f} с" + cry


if __name__ == "__main__":
    today = {k: v for k, v in HARMS.items() if not sys.argv[2:] or re.search(sys.argv[2], k)}; bad = 0
    if sys.argv[3:]: k, n = map(int, sys.argv[3].split("/")); today = dict(list(today.items())[k - 1::n])          # своя доля: «2/3» — вторая из трёх
    if not today: sys.exit("порч по такому шаблону нет")
    with ThreadPoolExecutor(int(sys.argv[1]) if len(sys.argv) > 1 else 2) as pool:
        # контроль — перед каждыми девятью порчами: проверка, которая падает через раз, «поймала» бы что угодно
        queue = [x for k, one in enumerate(today.items()) for x in ([("без порчи", None)] if k % 9 == 0 else []) + [one]]
        for name, fine, why in pool.map(lambda x: check(*x), queue):
            bad += not fine
            print(("ПОЙМАНА  " if fine else "ВЫЖИЛА   ") + name if name != "без порчи" else ("ПРОХОДИТ " if fine else "НЕ ИДЁТ  ") + name, "—", why, flush=True)
    print(f"порч {len(today)}, не поймано {bad}" if bad else f"порч {len(today)}, пойманы все")
    sys.exit(bool(bad))
