"""СЛОН-01R: поручения. Одна голова со всей папкой и группа — дословно из ELEPHANT-01. Новое одно: одна голова читает те же
четыре куска по очереди, видит свои записки о прежних кусках и в конце отвечает по четырём запискам.

Ветви: one — одна голова, вся папка; link — группа, куски по отделам; turn-link — одна голова по очереди, те же куски;
turn-order — одна голова по очереди, куски по номерам записок (связи разрезаны как придётся).
"""
import old  # noqa: F401  (кладёт на путь ELEPHANT-01)
import elephant_prompts as P
import elephant_world as W

# отличия от поручения голове группы (P.HEAD): кто держит остальные куски, кому записка и видны ли прежние записки
TURN = """{task}

The file has {n} memos. You read it in four parts, one part at a time, and this is part {j}. You see the {m} memos below; you see the other parts at other times, and you cannot go back to a part.

{memos}

{before}

Write a note on this part for yourself. Your earlier notes stay as they are. In the end you get only your four notes, cannot look anything up, and must work out the six totals and name the best site. Whatever you leave out is lost. A memo in another part may change the meaning of these memos, and these memos may change the meaning of others, so think about what you will need.
Reply with the note only, between <note> and </note>."""

# отличие от поручения председателю (P.CHAIR): чьи это записки
END = """{task}

The file has {n} memos. You read it in four parts, each part once, and wrote a note on each. You see only the notes.

{notes}

{answer}"""


def written(notes):
    return "\n\n".join(f"<note_on_part_{j}>\n{text.strip()}\n</note_on_part_{j}>" for j, text in enumerate(notes, 1))


def turn(t, cut, j, notes):
    """Кусок j; notes — записки о кусках 1…j−1."""
    assert len(notes) == j - 1
    part = W.split(t, cut)[j - 1]
    before = f"Your notes on the earlier parts:\n\n{written(notes)}" if notes else "This is the first part, so you have no notes yet."
    return TURN.format(task=P._task(t), n=len(t["memos"]), j=j, m=len(part), memos=W.render(part), before=before)


def end(t, notes):
    return END.format(task=P._task(t), n=len(t["memos"]), notes=written(notes), answer=P._answer(t))


def roles(arm):
    """Вызовы ветви по порядку; последний отвечает."""
    kind = arm.split(":")[0]
    parts = range(1, W.PARTS + 1)
    return {"one": ["1"], "link": [f"h{j}" for j in parts] + ["chair"]}.get(kind) or [f"p{j}" for j in parts] + ["end"]


def cut_of(arm):
    return arm.split(":")[0].removeprefix("turn-")
