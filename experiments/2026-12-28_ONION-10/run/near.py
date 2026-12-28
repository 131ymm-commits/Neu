"""ONION-10, попытка исправления: вместо старой копии соседа внутри программы — его нынешние куски, одной строкой списка подмен на пакет; код программ не меняется. Соберётся ли, говорит проверка компилятором.
python3 -B near.py СОСЕД ПРОГРАММА → /out/near.json, ошибки — /out/errors.txt"""
import json, os, sys, tomllib
import build as B
T, SITE = B.T, "https://github.com/storytold/"
near, app = sys.argv[1:]; trees = T.Trees(B.WORK); home, _ = T.chimera(trees, [near, app]); lock, root = home / "Cargo.lock", trees.homes[near]; theirs = lambda p: p.get("source", "").removeprefix("git+").split("?")[0].removesuffix(".git") == SITE + near
packs = lambda: tomllib.loads(lock.read_text())["package"]; before = sorted(p["name"] for p in packs() if theirs(p)); have = {tomllib.loads(f.read_text())["package"]["name"]: f.parent for f in root.glob("crates/*/Cargo.toml")}; swap = [n for n in before if n in have]
f = home / "Cargo.toml"; f.write_text(f.read_text() + f'\n[patch."{SITE}{near}"]\n' + "".join(f'"{n}" = {{ path = "{os.path.relpath(have[n], home)}" }}\n' for n in swap))
blocks = lock.read_text().split("\n[[package]]\n"); lock.write_text("\n[[package]]\n".join([blocks[0], *(b for b in blocks[1:] if f"{SITE}{near}?" not in b.split("dependencies = [")[0] and f"{SITE}{near}.git?" not in b.split("dependencies = [")[0])]))
B.answer.update({"сосед": near, "программа": app, "старых кусков соседа": before, "есть у него и сейчас": swap, "нет больше": [n for n in before if n not in have]}); B.save("near")
code, text = T.run("cargo", "metadata", "--format-version", "1", "--quiet", cwd=home, minutes=30, ok=False); B.answer["список сошёлся"] = code == 0
if code: B.answer["почему"] = text[-3000:]; B.save("near"); sys.exit(0)
B.answer["старых осталось"] = sorted(p["name"] for p in packs() if theirs(p)); it, bad = B.make(home, "--workspace", "--keep-going", cmd=("check",)); B.errors(bad, "errors"); B.answer["проверка компилятором"] = it; B.answer["ошибки у"] = {}
for k in bad: B.answer["ошибки у"][k.split(" ")[0]] = B.answer["ошибки у"].get(k.split(" ")[0], 0) + 1
B.save("near")
