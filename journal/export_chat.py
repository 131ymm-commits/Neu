"""Выгружает чат сессии Claude Code в markdown: реплики человека и текстовые ответы Claude.
Вызовы инструментов показаны одной строкой (что делалось), их выводы и системные вставки не включаются."""
import json, os, sys, re
src, dst = sys.argv[1], sys.argv[2]
# адрес сессии: переменная NEU_SESSION_URL (с 28.10.2026: прежде был вшит адрес одной сессии и попадал во все выгрузки)
# 30.11.2026: запасного адреса больше нет — без переменной в шапку шёл адрес чужой сессии (ERRORS № 261)
SESSION = os.environ.get('NEU_SESSION_URL') or 'не указана (переменная NEU_SESSION_URL не задана)'
out = [f'# Журнал чата сессии\n\nСессия: {SESSION}\n'
       'Формат: реплики человека — полностью (длинные вставки сокращены до начала), ответы Claude — полностью, '
       'действия — одной строкой. Выводы инструментов и служебные сообщения среды не включены. Время — UTC (Берлин: UTC+1 зимой, UTC+2 летом).\n']
def clean(t):
    t = re.sub(r'<system-reminder>.*?</system-reminder>', '', t, flags=re.S)
    t = re.sub(r'<command-[a-z-]+>.*?</command-[a-z-]+>', '', t, flags=re.S)
    t = re.sub(r'<local-command-[a-z-]+>.*?</local-command-[a-z-]+>', '', t, flags=re.S)
    return t.strip()
# Ключи и имена профилей не попадают в выгрузку: репозиторий открытый. 14.11.2026 автор вставил в чат строку токена Modal
# (ERRORS № 147). Правило по форме ключа, без самих значений; применяется ко всей выгрузке, включая сводки сжатия.
SECRETS = ((r'\b(ak|as)-[A-Za-z0-9]{12,}', r'\1-[скрыто]'),                    # токен Modal: id ak-…, секрет as-…
           (r'KGAT_[A-Za-z0-9]+', 'KGAT_[скрыто]'),                             # ключ API Kaggle
           (r'\b(gh[pousr]_|github_pat_)[A-Za-z0-9_]{16,}', r'\1[скрыто]'),     # токены GitHub
           (r'\bsk-[A-Za-z0-9_-]{16,}', 'sk-[скрыто]'),                         # ключи вида sk-…
           (r'(--profile[= ])\S+', r'\1[скрыто]'),                              # профиль Modal назван по имени пользователя
           (r'(profile activate )\S+', r'\1[скрыто]'),
           # 14.11.2026 (ERRORS № 159): идентификаторы Google Диска не пишутся в открытый репозиторий — ссылки на файлы
           # и папки Диска и Colab, параметры parentId / fileId и сами идентификаторы (смешанный регистр, 25–44 знака)
           (r'(colab\.research\.google\.com/drive/|drive\.google\.com/(?:file/d/|drive/folders/|open\?id=))[A-Za-z0-9_-]+', r'\1[скрыто]'),
           (r'ouid=\d+', 'ouid=[скрыто]'),
           (r"((?:parentId|fileId)\s*=\s*')[^']*'?", r"\1[скрыто]'"),
           # 01.12.2026 (ERRORS № 283, п. 2): правило ниже принимало за идентификатор хвост имени файла с датой
           # («2026-11-12_PLATON-01-report_session43.md» → «2026-[идентификатор Диска скрыт].md»). Кандидат, перед которым стоит «ГГГГ-» или
           # «ГГГГ-ММ-», — месяц или день в имени файла; его правило больше не трогает. Проверка — tools/test_export_redact.py.
           (r'\b(?<!\d{4}-)(?<!\d{4}-\d{2}-)[01](?=[A-Za-z0-9_-]*[A-Z])(?=[A-Za-z0-9_-]*[a-z])[A-Za-z0-9_-]{24,43}\b', '[идентификатор Диска скрыт]'))
def redact(t):
    for p, r in SECRETS: t = re.sub(p, r, t)
    return t
ENV = (("This session's worker process was restarted", 'перезапуск рабочего процесса сессии'),   # 09.11.2026: прежде шли как «Человек»
       ('Another Claude session sent a message', 'сообщение другой сессии или отчёт подагента'),
       # отчёт подагента ('<agent-message'): ветка zealous-carson с 15.11.2026 писала его одной строкой события среды (ERRORS № 166), ветка cool-noether
       # с 28.11.2026 — блоком «Отчёт подагента (среда, не человек)» (agent_report ниже). После слияния 30.11.2026 оставлен блок: он не теряет текст отчёта,
       # а строка здесь перехватывала сообщение раньше и делала agent_report мёртвым кодом (ERRORS № 283).
       ('[Request interrupted by user]', 'человек прервал ход Claude'))
def env_event(txt):
    for head, label in ENV:
        if txt.startswith(head): return f'\n- _событие среды (не человек): {label}_\n'
def agent_report(txt, ts):
    """Отчёт подагента, вернувшийся в сессию (28.11.2026: прежде шёл под заголовком «Человек (во время хода Claude)»)."""
    if txt.startswith('<agent-message'):
        if len(txt) > 4000: txt = txt[:1500] + f'\n\n[… отчёт сокращён, всего {len(txt)} символов …]'
        return f'\n---\n\n## Отчёт подагента (среда, не человек) · {ts}\n\n{txt}\n'
last_ts = None
for line in open(src):
    try: j = json.loads(line)
    except Exception: continue
    t, msg, ts = j.get('type'), j.get('message') or {}, (j.get('timestamp') or '')[:16].replace('T', ' ')
    c = msg.get('content')
    if t == 'user':
        r = j.get('toolUseResult')
        if isinstance(r, dict) and isinstance(r.get('answers'), dict) and r['answers']:
            out.append(f'\n---\n\n## Человек (ответ на вопрос Claude) · {ts}\n\n' + '\n'.join(f'- «{q[:300]}» → **{a}**' for q, a in r['answers'].items()) + '\n'); continue
        if isinstance(c, str): txt = clean(c)
        elif isinstance(c, list): txt = clean('\n'.join(x.get('text', '') for x in c if isinstance(x, dict) and x.get('type') == 'text'))
        else: txt = ''
        if txt.startswith('Stop hook feedback') or txt.startswith('[SYSTEM NOTIFICATION') or txt.startswith('<system-reminder>'): continue  # служебные сообщения среды, не реплики человека
        if txt and '<task-notification>' in txt:
            m = re.search(r'<summary>(.*?)</summary>', txt, re.S)
            out.append(f'\n- _событие среды (не человек): {(m.group(1) if m else "фоновая задача").strip()[:200]}_\n'); continue
        if txt and env_event(txt): out.append(env_event(txt)); continue
        if txt and agent_report(txt, ts): out.append(agent_report(txt, ts)); continue
        if txt.startswith('Stop hook feedback'):
            out.append(f'\n---\n\n## Проверка среды (stop hook, не человек) · {ts}\n\n{txt[:800]}\n'); continue
        if 'This session is being continued from a previous conversation' in txt[:600]:   # сводка при сжатии контекста (28.10.2026; с 11.2026 перед ней служебная пометка)
            out.append(f'\n---\n\n## Сводка контекста (среда, не человек) · {ts}\n\n_Сессия продолжена после сжатия контекста; сводку написала модель, она не слова человека. Сокращено._\n\n{txt[:1200]}\n'); continue
        if txt.startswith('# Workflow authoring reference') or txt.startswith('<skill-format>'):
            out.append('\n- _среда загрузила справку по Workflow (не человек)_\n'); continue
        if txt.startswith('Base directory for this skill:'):   # 09.11.2026: текст навыка, загруженный средой, шёл как «Человек» (ERRORS № 132)
            out.append('\n- _среда загрузила текст навыка (не человек)_\n'); continue
        if txt:
            if len(txt) > 4000: txt = txt[:1500] + f'\n\n[… вставка сокращена, всего {len(txt)} символов …]'
            out.append(f'\n---\n\n## Человек · {ts}\n\n{txt}\n')
    elif t == 'attachment' and (j.get('attachment') or {}).get('type') == 'queued_command':
        # сообщение человека, пришедшее во время хода (28.10.2026: до этого в журнал не попадало; ERRORS № 115)
        pr = j['attachment'].get('prompt')
        txt = clean(pr if isinstance(pr, str) else '\n'.join(x.get('text', '') for x in (pr or []) if isinstance(x, dict) and x.get('type') == 'text'))
        if txt and '<task-notification>' in txt:                      # уведомление фоновой задачи — среда, не человек
            m = re.search(r'<summary>(.*?)</summary>', txt, re.S)
            out.append(f'\n- _событие среды (не человек): {(m.group(1) if m else "фоновая задача").strip()[:200]}_\n')
        elif txt and env_event(txt): out.append(env_event(txt))
        elif txt and agent_report(txt, ts): out.append(agent_report(txt, ts))
        elif txt:
            if len(txt) > 4000: txt = txt[:1500] + f'\n\n[… вставка сокращена, всего {len(txt)} символов …]'
            out.append(f'\n---\n\n## Человек (во время хода Claude) · {ts}\n\n{txt}\n')
    elif t == 'assistant' and isinstance(c, list):
        for x in c:
            if x.get('type') == 'text' and x.get('text', '').strip():
                out.append(f'\n**Claude · {ts}**\n\n{x["text"].strip()}\n')
            elif x.get('type') == 'tool_use':
                inp = x.get('input', {})
                d = inp.get('description') or inp.get('subject') or inp.get('query') or inp.get('file_path') or inp.get('name') or ''
                out.append(f'- _действие: {x.get("name")} — {str(d)[:160]}_\n')
text = redact(''.join(out))   # ключи и идентификаторы Диска (правило ветки zealous-carson, ERRORS № 147 и № 159 той ветки)
text = re.sub(r'claude-(?:fable|mythos|opus|sonnet|haiku)-\d[\w.\-]*', '[идентификатор модели скрыт]', text)   # идентификатор модели сессии в репозиторий не идёт (30.11.2026)
open(dst, 'w').write(text)
print(len(out), 'blocks')
