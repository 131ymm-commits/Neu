"""ERRORS № 402: где решение «интервал не задевает 0» меняется, если вместо интервала бутстрепа (точка ± 1,96·ст. откл.; в lab_compare — двухвыборочный)
взять парный t-интервал (ddof 1, t₀.₉₇₅; kid/tstat.py). Обходит json сводок и сравнений и сравнивает пары полей X и X_pt (и словари minus_base / minus_base_pt).
python3 kid/recheck_t.py <вывод.json> <папка или файл> ...
Пишет все пары и отдельно — сменившие решение. Вывод описательный: прежние вердикты ожиданий не меняет (пост-хок)."""
import glob, json, os, sys


def excl(v):
    return v is not None and len(v) == 3 and all(isinstance(x, (int, float)) for x in v) and (v[1] > 0 or v[2] < 0)


def pairs(d, path=""):
    """Пары (путь, бутстреп, парный t) по всему дереву."""
    if isinstance(d, dict):
        for k, v in d.items():
            p = f"{path}/{k}"
            if not k.endswith("_pt") and f"{k}_pt" in d:
                w = d[f"{k}_pt"]
                if isinstance(v, dict) and isinstance(w, dict):
                    for m in v:
                        if m in w: yield f"{p}/{m}", v[m], w[m]
                elif isinstance(v, list) and isinstance(w, list):
                    yield p, v, w
            elif not k.endswith("_pt"):
                yield from pairs(v, p)


def main(out, srcs):
    files = []
    for s in srcs:
        files += sorted(glob.glob(os.path.join(s, "**", "*.json"), recursive=True)) if os.path.isdir(s) else [s]
    rows = []
    for f in files:
        try: d = json.load(open(f))
        except Exception: continue
        for p, b, t in pairs(d):
            if not (isinstance(b, list) and len(b) == 3 and isinstance(t, list) and len(t) == 3): continue
            rows.append({"file": f, "path": p, "boot": b, "pt": t, "boot_excl": excl(b), "pt_excl": excl(t)})
    ch = [r for r in rows if r["boot_excl"] != r["pt_excl"]]
    res = {"n_pairs": len(rows), "n_boot_excl": sum(r["boot_excl"] for r in rows), "n_pt_excl": sum(r["pt_excl"] for r in rows),
           "n_changed": len(ch), "changed": ch, "all": rows}
    json.dump(res, open(out, "w"), ensure_ascii=False, indent=1)
    print(f"пар бутстреп / парный t: {len(rows)}; не задевают 0: бутстреп {res['n_boot_excl']}, парный t {res['n_pt_excl']}; решение сменилось у {len(ch)}")
    for r in ch:
        print(f"  {r['file']}{r['path']}: бутстреп {r['boot']} → парный t {r['pt']}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
