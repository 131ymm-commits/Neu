"""ONION-09 †: какие перемены библиотеки стоят за правками. Место правки относится к первому виду, чьё слово в нём встретилось; без слова берёт вид соседнего места того же файла."""
import json, re, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
from publisher import blocks
KINDS = [("вопрос «сохранить?» теперь открывается через обёртку", r"UnsavedChangesDialog|DialogWords|runtime::env::Env;|unsaved_|\.note\(|HostedUnsaved"),
         ("тему выбирают для набора программ или для одной", r"Scope|AppChoice|ThemeMenu|appearance_menu|ModeChoice::System|SuiteView|ThemeLabels"),
         ("сочетание клавиш может быть и щелчком мыши", r"trigger\.chord|\.chord\b"),
         ("значок программы задаётся иначе", r"icon_png|AppIconSource"),
         ("цвета темы переименованы", r"[Aa]ccent|on_strong|TextOn|Status(Good|Warn|Bad|Info)|path_of|token\.path|button_edge|guide|on_accent"),
         ("вместо «да / нет» или числа — выбор из нескольких", r"SliderFill|LevelsFields|\.fill\(|ChannelLevel|meter\.peak|m\.peak|ChannelColor|DataChannel|peak"),
         ("пакеты соседней программы — из её папки", r"filmcraft-|storytold/filmcraft"),
         ("библиотека больше не двигает указатель сама", r"warp"),
         ("у записей новые поля и новые варианты", r"sampled|credit|handle|keys: None|use_defaults|group_attribute|room_tone|own_effects|_deleted|_hidden|font_size|text_color|aspect_lock|body_style|based_on|author|app_icons|custom|BasicFolder|Cinepak|RoundedCorners|rx, ry|left_out|mods, \.\.|Mode::Light, Contrast|loaded_icon_packs|out\.legend"),
         ("своё в списке зависимостей", r"chrono")]

def sort(patches):
    """{вид: {клон: [мест, строк]}}; строки — добавленные и убранные."""
    out = {name: {} for name, _ in KINDS}; out["прочее"] = {}
    for clone, text in patches.items():
        last = {}
        for file, old, new, _ in blocks(text):
            body = "\n".join(old + new); name = next((n for n, rule in KINDS if re.search(rule, body)), last.get(file, "прочее")); last[file] = name
            cell = out[name].setdefault(clone, [0, 0]); cell[0] += 1; cell[1] += len(old) + len(new)
    return {n: c for n, c in out.items() if c}

def complaints(texts):
    """Сколько разных жалоб стоит за ошибками: первая строка ошибки без места в файле."""
    heads = [re.sub(r"\s+", " ", m) for t in texts for m in re.findall(r"^(error(?:\[E\d+\])?: .+)$", t, re.M)]; return len(heads), len(set(heads))

def load(): return {p.stem: p.read_text() for p in sorted((HERE / "patches").glob("*.patch"))}

if __name__ == "__main__":
    s = sort(load())
    for n, c in s.items(): print(f"{n}: мест {sum(x[0] for x in c.values())}, строк {sum(x[1] for x in c.values())}, клонов {len(c)}: {c}")
    if "прочее" in s:
        for clone, text in load().items():
            for file, old, new, _ in blocks(text):
                if not any(re.search(rule, "\n".join(old + new)) for _, rule in KINDS): print("  ?", clone, file, (old + new)[:3])
