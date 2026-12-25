"""Цикл агента: модель зовёт инструменты, стенд исполняет их в песочнице. Одинаков для всех ветвей."""
import json, random, time

from judge import visible
from purse import FIELDS, Broke, cost, worst

TOOLS = [
    {'type': 'bash_20250124', 'name': 'bash'},
    {'type': 'text_editor_20250728', 'name': 'str_replace_based_edit_tool'},
    {'name': 'run_checks', 'description': 'Runs the example cases against your current files and reports how many pass, with details of the first failures. Takes no input.',
     'input_schema': {'type': 'object', 'properties': {}, 'additionalProperties': False}},
]
SYSTEM = '''You are a software engineer working in a Linux container that has no network access. Python 3.13 is installed; `pip list` shows the available third-party packages, and nothing else can be installed.
Each bash command runs in a new shell; the current directory is kept between commands. A command is stopped after 60 seconds, and background processes do not survive it.
The run_checks tool runs the example cases against your current files and reports the failures. Call it as often as you like.
The examples are only a sample. Your work will be judged on other cases of the same kinds: standard output and exit code must match exactly, standard error is not compared. Never hard-code the examples.
You can make at most {calls} tool calls. Keep working until everything asked for is done and the examples pass, then stop with one short sentence. Do not write tests, documents or features that were not asked for.'''


class Fatal(Exception): pass


def kind_of(e):
    """связь - судьба запроса неизвестна; занято - отказ до работы модели, платы нет; сбой - 5xx, плата неизвестна; запрос - наша ошибка."""
    s = getattr(e, 'status_code', None)
    if s is None: return 'связь' if ('Connection' in type(e).__name__ or 'Timeout' in type(e).__name__) else 'чужое'
    return 'занято' if s in (429, 529) else 'сбой' if s >= 500 else 'запрос'


def as_dict(b): return b.model_dump(exclude_none=True) if hasattr(b, 'model_dump') else dict(b)


def usage_of(r):
    u = r.usage; u = u.model_dump() if hasattr(u, 'model_dump') else dict(u)
    return {k: int(u.get(k) or 0) for k in FIELDS}


def call(client, purse, model, who, params, tokens_in, sleep=time.sleep, tries=8):
    w = worst(model, tokens_in, params['max_tokens'])
    for n in range(tries):
        purse.hold(w, who)
        try: r = client.messages.create(model=model, **params)
        except Exception as e:
            k = kind_of(e); purse.settle(w, w if k in ('связь', 'сбой') else 0.0, who, k)
            if k in ('запрос', 'чужое') or n == tries - 1: raise Fatal(f'{k}: {type(e).__name__} {str(e)[:400]}') from e
            ra = getattr(getattr(e, 'response', None), 'headers', {}).get('retry-after') if getattr(e, 'response', None) is not None else None
            sleep(min(60.0, float(ra)) if ra and str(ra).replace('.', '', 1).isdigit() else min(60.0, 2 ** n + random.random()))
            continue
        u = usage_of(r); c = cost(model, u); purse.settle(w, c, who, 'вызов', u)
        return r, u, c
    raise Fatal('повторы кончились')


def clean(messages):
    """Для записи: без подписей размышлений (длинные и бесполезные вне исходного счёта)."""
    out = []
    for m in messages:
        c = m['content']
        if isinstance(c, list): c = [{k: v for k, v in as_dict(b).items() if k != 'signature'} for b in c]
        out.append({'role': m['role'], 'content': c})
    return out


def run(client, purse, model, who, task, tools, max_calls=60, max_cost=0.25, max_tokens=16_000, max_context=95_000, effort='medium', sleep=time.sleep):
    """tools: имя -> функция(вход) -> (текст, ошибка ли). Возвращает запись прогона: чем кончился, вызовы, цена, переписка."""
    system = SYSTEM.format(calls=max_calls); messages = [{'role': 'user', 'content': task}]
    rec = {'кто': who, 'модель': model, 'вызовы': [], 'инструменты': {}, 'цена': 0.0, 'конец': None, 'секунд': None}
    t0 = time.monotonic(); used = 0; upper = len((system + task + json.dumps(TOOLS)).encode()) + 2500
    try:
        while True:
            if rec['цена'] + worst(model, upper, max_tokens) > max_cost + worst(model, 0, max_tokens): rec['конец'] = 'предел цены прогона'; break
            r, u, c = call(client, purse, model, who, {'system': system, 'messages': messages, 'tools': TOOLS, 'max_tokens': max_tokens, 'thinking': {'type': 'adaptive'},
                                                       'output_config': {'effort': effort}, 'cache_control': {'type': 'ephemeral'}}, upper, sleep)
            rec['цена'] += c; rec['вызовы'].append({**u, 'цена': c, 'стоп': r.stop_reason, 'с': round(time.monotonic() - t0, 1)})
            messages.append({'role': 'assistant', 'content': r.content})
            uses = [b for b in r.content if b.type == 'tool_use']; context = sum(u.values())
            if r.stop_reason == 'refusal': rec['конец'] = 'отказ модели'; rec['отказ'] = str(getattr(r, 'stop_details', None)); break
            if r.stop_reason == 'end_turn' or (r.stop_reason == 'stop_sequence'): rec['конец'] = 'модель закончила'; break
            if r.stop_reason not in ('tool_use', 'max_tokens'): rec['конец'] = f'остановка {r.stop_reason}'; break
            results = []
            for b in uses:
                if r.stop_reason == 'max_tokens': txt, bad = 'This call was cut off at the output limit and was not run. Send smaller pieces.', True
                elif used >= max_calls: txt, bad = 'The limit of tool calls is reached.', True
                else:
                    used += 1; rec['инструменты'][b.name] = rec['инструменты'].get(b.name, 0) + 1
                    f = tools.get(b.name)
                    try: txt, bad = f(b.input if isinstance(b.input, dict) else {}) if f else (f'unknown tool {b.name}', True)
                    except (KeyError, TypeError, ValueError) as e: txt, bad = f'bad input: {type(e).__name__} {e}', True
                results.append({'type': 'tool_result', 'tool_use_id': b.id, 'content': visible(txt) or '(no output)', **({'is_error': True} if bad else {})})
            content = results or [{'type': 'text', 'text': 'Your last message was cut off at the output limit. Go on.'}]
            messages.append({'role': 'user', 'content': content}); upper = context + len(json.dumps(content, ensure_ascii=False).encode()) + 500
            if used >= max_calls: rec['конец'] = 'предел вызовов инструментов'; break
            if context > max_context: rec['конец'] = 'предел контекста'; break
    except Broke as e: rec['конец'] = 'кошелёк'; rec['ошибка'] = str(e)
    except Fatal as e: rec['конец'] = 'сбой API'; rec['ошибка'] = str(e)
    rec['секунд'] = round(time.monotonic() - t0, 1); rec['использовано вызовов инструментов'] = used; rec['переписка'] = [{'role': 'system', 'content': system}, *clean(messages)]
    return rec
