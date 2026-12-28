"""ONION-10: что судья стирает из ответов и чего не трогает. python3 -B test_masks.py"""
import os, tempfile
for k in ("WORK", "OUT", "CACHE"): os.environ.setdefault(k, tempfile.gettempdir())
import judge as J
same = lambda a, b: J.plain(a) == J.plain(b)
# время, которое программа измерила сама: два прогона пишут разное, судья видит одно
for a, b in (('"ms":7.4,"path"', '"ms":12,"path"'), ('{\\"ms\\":0.029794}', '{\\"ms\\":3.0395e-2}'), ('"layoutMs": 46.7,', '"layoutMs": 1.6,'), ('\\"cookMs\\":4.1039', '\\"cookMs\\":3.18'), ('"openSeconds": 0.0019,', '"openSeconds": 0.002,'),
             ('"render_fps": 110.29,\n    "seconds": 0.435\n', '"render_fps": 91.05,\n    "seconds": 0.5\n'), ('"seconds":0.03295168,"timing":{"encode_seconds":0.027}', '"seconds":0.03099,"timing":{"encode_seconds":0.03}'), ('exported /tmp/spot/room/out.gif in 0.1s', 'exported /tmp/spot/room/out.gif in 0.0s'),
             ('rendered 480x270 in 10.8 ms → /tmp', 'rendered 480x270 in 12.0 ms → /tmp'), ('cli snapshot: done in 3.25 s (184 frames', 'cli snapshot: done in 3.30 s (184 frames'), ('done: Main → /tmp/spot/room/main.mp4 in 0.03s\\ntiming', 'done: Main → /tmp/spot/room/main.mp4 in 0.04s\\ntiming'), ('(315×405, 68.6 ms, 103 glyphs)', '(315×405, 163.8 ms, 103 glyphs)'), ('CPU path tracer, 0.04 s)', 'CPU path tracer, 0.05 s)')): assert J.plain(a) != a and same(a, b), (a, J.plain(a), J.plain(b))
# настройки, размеры и содержимое остаются: разницу в них судья обязан увидеть
for a, b in (('"performance":"accelerated","seconds":1,', '"performance":"accelerated","seconds":2,'), ('"durationSeconds": 10.0', '"durationSeconds": 11.0'), ('"budgetMs": 62.6, "costMs": 2.5', '"budgetMs": 62.6, "costMs": 2.6'), ('"timeMs": 1798459200000', '"timeMs": 1798459200001'), ('rendered 480x270 in 10.8 ms', 'rendered 480x271 in 10.8 ms'),
             ('exported /tmp/a.gif in 0.1s', 'exported /tmp/b.gif in 0.1s'), ('(2 ch, 44100 Hz, 4.00 s)', '(2 ch, 44100 Hz, 4.01 s)'), ('"items": 3', '"items": 4'), ('"timecode_fps": 24', '"timecode_fps": 25')): assert not same(a, b), a
# что сказала сломавшаяся проверка: берётся её текст, прошедшие молчат
told = J.broken('<testsuites><testsuite name="a::it"><testcase name="one"/><testcase name="two"><failure message="panicked at x.rs:3:5" type="test failure">left: 1&#10;right: 2</failure><system-err>x</system-err></testcase></testsuite></testsuites>'); assert told == {"a::it two": "panicked at x.rs:3:5 left: 1\nright: 2"}, told
print("маски верны")
