# начало: пусто
# вместе: 4
# УИА: почему проверка глубины на раннере решила «рано» (04:32 UTC, 30.12.2026). Копия модели печатает, из чего сложился срок: распаковка пробной глубокой упаковки, подъём нынешней — по часам, процессором и одно чтение с диска. Второй раз — после исправления: цены проб без диска, рядом — в каких упаковках живёт программа. Бесплатно.
set -u; o=$1; w=/tmp/depth; mkdir -p "$w/tmp"; rustc -V
cat > "$w/say.py" <<'КОНЕЦ'
"""Копия модели с печатью: из чего складывается срок глубины. python3 -B say.py ОТКУДА КУДА"""
import shutil, sys
from pathlib import Path
src, out = map(Path, sys.argv[1:]); shutil.rmtree(out, ignore_errors=True); shutil.copytree(src, out, ignore=shutil.ignore_patterns("target"))
def put(f, old, new):
    t = f.read_text(); assert t.count(old) == 1, (f, t.count(old), old); f.write_text(t.replace(old, new))
put(out / "src/mind.rs", "        let days = longer.checked_div(back).unwrap_or(NEVER).min(NEVER);\n", """        let days = longer.checked_div(back).unwrap_or(NEVER).min(NEVER);
        let one = homes(&shared.read(), &some[0].pages[..1]); let (wall, cpu, read, len) = shared.parts(&one);
        eprintln!("ГЛУБИНА страниц в пробе {}, проб {}, глубокая распаковка {:.2} мс, упаковка {} КБ | нынешняя: по часам {:.2} мс, процессор {:.2}, чтение {:.2}, {} КБ | срок {} суток", some[0].pages.len(), tried.len(), sum(|t| t.2) as f64 / 1e6 / tried.len() as f64, sum(|t| t.1) / 1000 / tried.len() as u64, wall, cpu, read, len / 1000, days);
""")
put(out / "src/store.rs", "    /// Забыть упаковку и её образцы: следующий подъём будет с диска.\n", """    pub fn parts(&self, packs: &[u32]) -> (f64, f64, f64, u32) {
        let p = self.read().env.cells.info[packs[0] as usize].clone().unwrap(); let desk = self.desk();
        let mut all = vec![];
        for _ in 0..5 {
            desk.clear(); p.cool();
            let (t, c) = (Instant::now(), work()); p.unfold(&desk, |_| {}); let (t, c) = (t.elapsed().as_secs_f64() * 1e3, (work() - c) as f64 / 1e6);
            p.cool(); let r = Instant::now(); let mut y = vec![0; p.spec.len as usize]; p.file.read_exact_at(&mut y, p.spec.off).unwrap();
            all.push((t, c, r.elapsed().as_secs_f64() * 1e3));
        }
        all.sort_by(|a, b| a.0.total_cmp(&b.0));
        eprintln!("  пять подъёмов: {:?}", all.iter().map(|x| format!("{:.2}/{:.2}/{:.2}", x.0, x.1, x.2)).collect::<Vec<_>>());
        (all[2].0, all[2].1, all[2].2, p.spec.len)
    }

    /// Забыть упаковку и её образцы: следующий подъём будет с диска.
""")
put(out / "tests/store.rs", "    // быстрый дом программы — в упаковках до двух обычных\n", """    eprintln!("ДОМА: нужное программе {:?}; самые большие упаковки: программа {}, read {}, unread {}, leafed {}; подъёмы {:?}, место {:?}", house(&s, 0), largest(file(program)), largest(file(read)), largest(file(node("unread"))), largest(file(leafed)), s.read().groups[0].lift, s.read().groups[0].place);
""")
КОНЕЦ
python3 -B "$w/say.py" uia/store "$w/store"; cd "$w/store"; export CARGO_TARGET_DIR="$w/target"
b=$(cargo test --release --no-run --message-format=json 2>/dev/null | python3 -I -c 'import json, sys; [print(x["executable"]) for x in map(json.loads, sys.stdin) if x.get("executable") and x["profile"]["test"] and x["target"]["name"] == "store"]')
for n in 1 2 3; do echo "== раз $n"; sudo env TMPDIR="$w/tmp" timeout 300 "$b" deep_and_back --nocapture --test-threads 1 2>&1 | grep -E "ГЛУБИНА|ДОМА|пять|panicked|test result"; done
df "$w/tmp" | tail -1; lscpu | grep "Model name"
