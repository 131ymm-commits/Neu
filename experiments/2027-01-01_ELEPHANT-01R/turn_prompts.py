"""СЛОН-01R: поручения. Одна голова со всей папкой и группа — дословно из ELEPHANT-01. Новые две ветви читают те же четыре куска, что группа.

Ветви: one — одна голова, вся папка; link — группа: куски по отделам, у каждого свой читатель, записки сводит председатель;
parts — одна голова, вся папка одним вызовом, но разложена на те же четыре куска, и её просят написать записку по каждому;
turn — одна голова читает те же куски по очереди, видит свои прежние записки и отвечает по четырём запискам.
bareone, barelink, bareturn — те же поручения, но без строки и справки Claude Code: так шла первая проба.
"""
from pathlib import Path

import old  # noqa: F401  (кладёт на путь ELEPHANT-01)
import elephant_prompts as P
import elephant_world as W

# В ELEPHANT-01 головы шли через Claude Code, и он дописывал к каждому поручению строку и справку о среде: 432 токена (счёт — gha_out/elephant_tokens/log.txt).
# Без них, в первой пробе, группа думала в полтора раза меньше. Текст записан с самой программы той же версии, 2.1.358; день — как в архиве,
# имя папки другое, но той же длины в токенах.
SYSTEM = [{"type": "text", "text": text} for text in ("You are a Claude agent, built on Anthropic's Claude Agent SDK.", P.SYSTEM)]
NOTE = {"role": "system", "content": (Path(__file__).parent / "claude_code_note.txt").read_text(encoding="utf-8")}
BENCH = P.sha(SYSTEM[0]["text"] + NOTE["content"])[:12]


def base(arm):
    """Способ чтения без пометки об обёртке: barelink → link."""
    return arm.removeprefix("bare")


def request(arm, prompt):
    """Системная часть и сообщения вызова, и метка стенда: со справкой Claude Code или без неё."""
    user = {"role": "user", "content": prompt}
    if arm != base(arm):
        return {"system": P.SYSTEM, "messages": [user]}, None
    return {"system": SYSTEM, "messages": [user, NOTE]}, BENCH

WARNING = "A memo in another part may change the meaning of these memos, and these memos may change the meaning of others, so think about what you will need."      # та же подсказка, что у головы группы

PARTS = """{task}

Here is the whole file, {n} memos, laid out in four parts.

{parts}

Go through the file one part at a time and write a note on each part, with everything from that part that you will need in the end. """ + WARNING + """ Put the note on part 1 between <note_on_part_1> and </note_on_part_1>, and so on for the other three. Then work out the six totals from your four notes and name the best site.

{answer}"""

# отличия от поручения голове группы (P.HEAD): кто держит остальные куски, кому записка и видны ли прежние записки
TURN = """{task}

The file has {n} memos. You read it in four parts, one part at a time, and this is part {j}. You see the {m} memos below; you see the other parts at other times, and you cannot go back to a part.

{memos}

{before}

Write a note on this part for yourself. Your earlier notes stay as they are, so count only the memos of this part; if these memos change something in an earlier part, say so separately. In the end you get only your four notes, cannot look anything up, and must work out the six totals and name the best site. Whatever you leave out is lost. """ + WARNING + """
Reply with the note only, between <note> and </note>."""

# отличие от поручения председателю (P.CHAIR): чьи это записки
END = """{task}

The file has {n} memos. You read it in four parts, each part once, and wrote a note on each. You see only the notes.

{notes}

{answer}"""


def written(notes):
    return "\n\n".join(f"<note_on_part_{j}>\n{text.strip()}\n</note_on_part_{j}>" for j, text in enumerate(notes, 1))


def parts(t):
    """Вся папка одним поручением, разложена по отделам — теми же кусками, что у группы."""
    shelves = "\n\n".join(f"<part_{j}>\n{W.render(part)}\n</part_{j}>" for j, part in enumerate(W.split(t, "link"), 1))
    return PARTS.format(task=P._task(t), n=len(t["memos"]), parts=shelves, answer=P._answer(t))


def turn(t, j, notes):
    """Кусок j; notes — записки о кусках 1…j−1."""
    assert len(notes) == j - 1
    part = W.split(t, "link")[j - 1]
    before = f"Your notes on the earlier parts:\n\n{written(notes)}" if notes else "This is the first part, so you have no notes yet."
    return TURN.format(task=P._task(t), n=len(t["memos"]), j=j, m=len(part), memos=W.render(part), before=before)


def end(t, notes):
    return END.format(task=P._task(t), n=len(t["memos"]), notes=written(notes), answer=P._answer(t))


def roles(arm):
    """Вызовы ветви по порядку; последний отвечает."""
    some = range(1, W.PARTS + 1)
    return {"one": ["1"], "parts": ["1"], "link": [f"h{j}" for j in some] + ["chair"], "turn": [f"p{j}" for j in some] + ["end"]}[base(arm)]
