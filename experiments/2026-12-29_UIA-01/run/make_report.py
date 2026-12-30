"""УИА-01: отчёт собирается отсюда, числа — из ответа analyse.py. python3 -B make_report.py ПАПКА_gha_out [ОТВЕТ.json] > ../REPORT.md
Разделы и таблицы написаны до основных данных; после них — всё из summary.py и вид чисел в таблице ожиданий."""
import io, json, re, sys, tempfile
from contextlib import redirect_stdout
from pathlib import Path
import analyse as A, chart as C, expected as E, sheets as T, words as W, verdict as V, summary as M          # свои — раньше всего: verdict ставит впереди папку ONION-13
HERE, FIG = Path(__file__).resolve().parent, "fig_place_launch.svg"

def kept(out):
    """Сохранность: задания, где все байты на месте, и где нет."""
    bad = {k: x for k, x in out["все байты на месте"].items() if x != "да"}; done, all_ = out["заданий"]
    cut = [k for k, x in bad.items() if x == "не снято"]; bad = {k: x for k, x in bad.items() if k not in cut}; done -= len(cut)
    return f"Содержимое среды сверено с исходным до байта в {done} заданиях из {all_}: после укладки, после каждого круга, в конце жизни, после чтений. " + ("Не дошли до последней сверки: " + "; ".join(T.NAMES.get(k, k) for k in cut) + " — сделанные сверки сошлись. " if cut else "") + ("**Не сошлось: " + "; ".join(f"{k} — {x}" for k, x in bad.items()) + ".**" if bad else "**Расхождений нет ни одного.**") + (" Служебный процесс жаловался: " + "; ".join(f"{k} — «{' / '.join(x.split(chr(10)))[-300:]}»" for k, x in out["жалобы среды"].items()) + "." if out["жалобы среды"] else " Служебный процесс ни на что не пожаловался.")
def hopes(out):
    """Таблица ожиданий и счёт."""
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "r.json"; f.write_text(json.dumps(out, ensure_ascii=False)); said = io.StringIO()
        with redirect_stdout(said): E.main(f)
    rows, score = said.getvalue().strip().rsplit("\n", 1); part = re.compile(r"(?<= )0\.\d{4,}(?= \|)"); pair = re.compile(r"\[([\d.]+), ([\d.]+)\]"); point = re.compile(r"(?<=\d)\.(?=\d)")          # доли — в процентах, точка — запятой, списки — без скобок
    return "\n".join(point.sub(",", part.sub(lambda m: f"{100 * float(m[0]):.1f} %", pair.sub(r"\1 против \2", x))).replace("['", "").replace("']", "").replace("', '", " / ") for x in rows.split("\n")), point.sub(",", score)
def body(out, later=()):
    """later — слова, написанные после данных: чем ещё это объяснить, папка и чтение, ночная работа, что стоит за «вразнобой», проверки и теоремы, ещё одна граница. На выдуманных замерах их нет."""
    late = dict(later); more = lambda k: "\n\n" + late[k] if k in late else ""; rows, score = hopes(out); s = out["наборы"]; said, bad, missing = s["всеядность"]
    places = f"**По правилу: {said}.** " + ("Проиграла DwarFS с умолчаниями на наборах: " + "; ".join(T.NAMES[x] for x in bad) + ". " if bad else "") + ("Не сняты: " + "; ".join(T.NAMES[x] for x in missing) + ". " if missing else "")
    guess = "; ".join(f"{what} — **{s['догадки'][k]}**" for k, what in (("вид", "угадывание вида данных"), ("соседи", "подбор похожих соседей")))
    return [("Как делал", W.HOW + "\n\n" + W.RULE),
        ("Место и запуск восемнадцати программ", f"![Место и задержка запуска по видам]({FIG})\n\n" + T.launch(out) + "\n\n«Дольше диска» — сравнение с обычным диском без записи запуска, у обеих рук. Место среды — наибольшее по раннерам и кругам, готового вида — наименьшее.\n\n**Что решил бы каждый готовый вид, пройди он границу по времени:**\n\n" + T.chances(out) + "\n\n**Место среды по ходу опыта:**\n\n" + T.path(out) + more("папка")),
        ("Чем среда хуже и чем лучше", "Список назван в плане заранее, здесь он целиком. «Хуже» и «лучше» — разница больше десятой части в одну сторону на всех трёх раннерах; «вразнобой» — раннеры разошлись.\n\n" + T.against(out) + more("разнобой") + "\n\n**Дело: двенадцать инструментов подряд.**\n\n" + T.works(out) + "\n\n**Память: все восемнадцать разом.**\n\n" + T.memory(out)),
        ("Место на семи наборах", places + "\n\n" + T.places(out) + f"\n\n**Две догадки среды.** По правилу: {guess}. Догадка остаётся, если хотя бы на одном новом наборе даёт не меньше 1 % места; доля — среднее по двум порядкам включения.\n\n" + T.shares(out)),
        ("Чтение", T.reading(out) + "\n\n**Чтения не бесплатны:** прочитанное дважды среда держит в быстрых копиях, пока по нему не перестанут ходить.\n\n" + T.after(out)),
        ("Жизнь: 90 суток по расписанию", "Раннер один, расписание выдуманное, поэтому в решение этот ответ не входит.\n\n" + T.life(out) + "\n\n**Во что обошлись бы другие порядки** — счёт по измеренным ценам, а не замер: сколько секунд ушло бы на запуски и на место.\n\n" + T.policies(out) + more("ночи")),
        ("Цена порядка", T.nights(out) + "\n\n" + T.order(out)),
        ("Сохранность", kept(out) + more("доказано")),
        ("Ожидания, записанные до данных", rows + "\n\n" + score[0].upper() + score[1:] + "."),
        *([("Чем ещё это объяснить", late["соперники"])] if "соперники" in late else []),
        ("Границы", W.LIMITS + late.get("границы", ""))]
def report(out, summary, after, later=()):
    """summary — раздел «Итог», after — что дальше, later — вставки body; всё это пишется после данных."""
    parts = [("Итог", summary), *body(out, later), ("Что дальше", after), ("Как повторить", W.REPEAT)]
    return "\n\n".join(f"## {i}. {name}\n\n{text}" for i, (name, text) in enumerate(parts, 1))
def minus(text): return re.sub(r"(?<=[ …])-(?=\d)(?<!xz -)(?<!zstd -)", "−", text)  # знак минуса в таблицах; ключи xz и zstd не трогает
def whole(out): return minus(report(out, M.text(out), M.after(out), {"папка": M.folder(out), "разнобой": M.mixed(out), "ночи": M.labour(out), "доказано": M.proofs(out), "соперники": M.rivals(out), "границы": M.limits(out)}))
def main(base, answer=None):
    if answer is None: answer = Path(tempfile.mkdtemp()) / "answer.json"; A.main(base, answer)
    out = json.loads(answer.read_text()); out[M.MORE] = M.beyond(base); (HERE.parent / FIG).write_text(C.svg(C.points(out))); print(M.head(out) + "\n\n" + W.WORDS + "\n\n" + whole(out))
if __name__ == "__main__":
    with redirect_stdout(io.StringIO()) as page: main(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else None)
    print("# УИА-01" + page.getvalue().split("# УИА-01", 1)[1], end="")          # до заголовка — то, что печатает разбор
