#!/bin/bash
# check.sh ПАПКА: собрать доказательства папки (lean или math) и проверить, на что они опираются.
# Падает, если не сошлось доказательство, если где-то стоит пропуск (sorry) или своя аксиома.
# Главные теоремы со всем, на что они опираются, проверяют ещё две чужие программы из состава Lean: con-leche, чья
# собственная надёжность доказана, и nanoda, ядро на Rust.
set -euo pipefail
cd "$(dirname "$0")/$1"
lib=$(sed -n '/lean_lib/,$ s/^name = "\(.*\)"/\1/p' lakefile.toml | head -1)
lake build 2>&1 | grep -v '^✔\|^trace: \|consider adding `module`\|Ran .*:irArts'
lake env lean "$lib/Audit.lean" > .lake/axioms.txt
python3 - .lake/axioms.txt "$lib/Audit.lean" <<'P'
import re, sys
text, asked = open(sys.argv[1]).read(), re.findall(r"#print axioms (\S+)", open(sys.argv[2]).read())
said = dict(re.findall(r"'(\S+)' depends on axioms: \[([^\]]*)\]", text)) | {n: "" for n in re.findall(r"'(\S+)' does not depend on any axioms", text)}
usual = {"propext", "Classical.choice", "Quot.sound"}
bad = {n: said.get(n, "нет ответа") for n in asked if n not in said or not {a.strip() for a in said[n].split(",") if a.strip()} <= usual}
print(f"главных теорем: {len(asked)}, на обычных основаниях: {len(asked) - len(bad)}")
if bad: sys.exit(f"не прошли: {bad}")
P
lake env leanexport "$lib" -- $(sed -n 's/^#print axioms //p' "$lib/Audit.lean") > .lake/main.ndjson
con-leche .lake/main.ndjson 2>&1 | tail -1
echo '{"use_stdin": true, "permitted_axioms": ["propext", "Classical.choice", "Quot.sound"], "unpermitted_axiom_hard_error": true, "nat_extension": true, "string_extension": true, "print_success_message": true}' > .lake/nanoda.json
nanoda_bin .lake/nanoda.json < .lake/main.ndjson 2>&1 | grep -o 'Checked .* no typechecker errors' | sed 's/^/nanoda: /'
