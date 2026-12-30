"""УИА-01: абзац решения. Написан до данных: план (§5) велит ставить рядом с решением, на сколько среда меньше лучшего годного готового вида и чем она хуже его и обычного диска."""
import sheets as T, verdict as V

def one(name, r, size):
    """Ответ по одному состоянию — одной фразой."""
    best = r["лучший годный"]; head = f"**{name.capitalize()} — «{r['ответ']}»:** {T.mb(r['место'])} МБ, запуск {r['запуск']}"
    if best is None: return head + "; годного готового вида нет."
    gap = r["меньше его на"]; return head + f"; лучший годный готовый вид — «{best}», {T.mb(size(best))} МБ, среда {'меньше' if gap > 0 else 'больше'} его на {T.num(100 * abs(gap), 1)} %."
def worse(out, rival):
    """Чем хуже и чем лучше соперника — весь обязательный список, без выбора."""
    found = {}
    for what, (said, _) in out["против"][rival].items(): found.setdefault(said, []).append(what)
    return " ".join(f"**{said.capitalize()}:** {'; '.join(found[said])}." for said in ("хуже", "лучше", "наравне", "вразнобой") if said in found)
def decision(out):
    size = lambda k: min(out["место, байт"][k]); best = out["состояния"]["знакомая"]["лучший годный"] or out["состояния"]["остывшая"]["лучший годный"]
    rows = [f"**Решение по правилу: {out['решение']}.**", *(["- **Среда подвела:** " + "; ".join(out["среда подвела"]) + ". Поэтому оба ответа — «нет», какими бы ни вышли место и запуск."] if out["среда подвела"] else []), *(f"- {one(s, out['состояния'][s], size)}" for s in V.STATES)]
    for rival, name in dict.fromkeys([(best, f"готовым видом «{best}»"), (V.PLAIN, "обычным диском")]):
        if rival in out["против"]: rows.append(f"- Среда рядом с {name}. {worse(out, rival)}")
    return "\n".join(rows)
