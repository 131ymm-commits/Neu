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
The examples are only a sample. Your work will be judged on other cases: standard output and exit code must match exactly, standard error is not compared. Never hard-code the examples.
Limits: {calls} tool calls for the whole work, and {reply} tokens for one reply, thinking included, so write long files in pieces. Your context holds {context} tokens. When it is full, you start again from the task text with an empty memory, and only the files in /work stay: view only what you need and save your work early. You are told when a limit is near.
Keep working until everything asked for is done and the examples pass, then stop with one short sentence. Do not write tests, documents or features that were not asked for.'''
AGAIN = '''

---
You have already worked on this task. Your context was full, so you start again from this text and remember nothing. The files in /work are as you left them: look at them first and call run_checks to see what is still missing. Tool calls left: {left}.'''
UNKNOWN = ('связь', 'сбой', 'битый ответ')      # был ли выставлен счёт, неизвестно: пишется худшая цена


class Fatal(Exception): pass
class Torn(Exception): pass


def kind_of(e):
    """связь - судьба запроса неизвестна; занято - отказ до работы модели, платы нет; сбой - 5xx, плата неизвестна; битый ответ - пришёл без счёта токенов; запрос - наша ошибка."""
    if isinstance(e, Torn): return 'битый ответ'
    s = getattr(e, 'status_code', None)
    if s is None: return 'связь' if ('Connection' in type(e).__name__ or 'Timeout' in type(e).__name__) else 'чужое'
    return 'занято' if s in (429, 529) else 'сбой' if s >= 500 else 'запрос'


def as_dict(b): return b.model_dump(exclude_none=True) if hasattr(b, 'model_dump') else dict(b)


def usage_of(r):
    try:
        u = r.usage; u = u.model_dump() if hasattr(u, 'model_dump') else dict(u); u = {k: int(u.get(k) or 0) for k in FIELDS}
        if not u['output_tokens'] and not sum(u.values()) or not isinstance(r.content, list) or not r.stop_reason: raise ValueError('нет токенов, содержания или причины остановки')
        return u
    except (AttributeError, TypeError, ValueError) as e: raise Torn(f'{type(e).__name__} {str(e)[:200]}') from e


def call(client, purse, model, who, params, tokens_in, sleep=time.sleep, tries=8, lost=2):
    """tries - попыток всего; lost - сколько раз терпим обрыв с неизвестной платой: каждый записан по худшей цене."""
    w = worst(model, tokens_in, params['max_tokens'])
    for n in range(tries):
        purse.calm(sleep); purse.hold(w, who)
        try: r = client.messages.create(model=model, **params); u = usage_of(r)
        except Exception as e:
            k = kind_of(e); purse.settle(w, w if k in UNKNOWN else 0.0, who, k)
            if k in UNKNOWN: lost -= 1; purse.trouble(30)
            if k in ('запрос', 'чужое') or n == tries - 1 or lost <= 0: raise Fatal(f'{k}: {type(e).__name__} {str(e)[:400]}') from e
            ra = getattr(getattr(e, 'response', None), 'headers', {}).get('retry-after') if getattr(e, 'response', None) is not None else None
            sleep(min(60.0, float(ra)) if ra and str(ra).replace('.', '', 1).isdigit() else min(60.0, 2 ** n + random.random()))
            continue
        c = cost(model, u); purse.settle(w, c, who, 'вызов', u)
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


def near(told, parts):
    """Строки о близких пределах: каждая по разу на 70 и на 90 %."""
    out = ''
    for name, (p, text) in parts.items():
        t = 90 if p >= .9 else 70 if p >= .7 else 0
        if t and (name, t) not in told: told |= {(name, 70), (name, t)}; out += f'\n[limit: {text}]'
    return out


def run(client, purse, model, who, task, tools, max_calls=60, max_cost=0.25, max_tokens=16_000, max_context=95_000, effort='medium', sleep=time.sleep, fresh=4):
    """tools: имя -> функция(вход) -> (текст, ошибка ли). Счёт модели полон - работа идёт дальше в новом (всего до fresh): память пуста, файлы целы. Возвращает запись прогона."""
    system = SYSTEM.format(calls=max_calls, reply=max_tokens, context=max_context); base = len((system + json.dumps(TOOLS)).encode()) + 2500; old = [{'role': 'system', 'content': system}]
    rec = {'кто': who, 'модель': model, 'вызовы': [], 'инструменты': {}, 'цена': 0.0, 'конец': None, 'секунд': None, 'счетов': 0}
    t0 = time.monotonic(); used = 0; told = set()

    def start(text):
        """Новый счёт. upper - вход в токенах с запасом (байт на токен) для кошелька; guess - ожидаемый (2 байта на токен; счёт токенов 25.12.2026: исходники и справка 2,5-3, примеры 1,6-2,8) для пределов прогона."""
        rec['счетов'] += 1; n = base + len(text.encode()); return [{'role': 'user', 'content': text}], n, n // 2

    messages, upper, guess = start(task)
    try:
        while True:
            if rec['цена'] + worst(model, guess, max_tokens) > max_cost + worst(model, 0, max_tokens): rec['конец'] = 'предел цены прогона'; break
            r, u, c = call(client, purse, model, who, {'system': system, 'messages': messages, 'tools': TOOLS, 'max_tokens': max_tokens, 'thinking': {'type': 'adaptive'},
                                                       'output_config': {'effort': effort}, 'cache_control': {'type': 'ephemeral'}}, upper, sleep)
            rec['цена'] += c; rec['вызовы'].append({**u, 'цена': c, 'стоп': r.stop_reason, 'с': round(time.monotonic() - t0, 1), 'счёт': rec['счетов'], 'модель ответа': getattr(r, 'model', None), 'id ответа': getattr(r, 'id', None)})
            cut = r.stop_reason == 'max_tokens'
            if r.content: messages.append({'role': 'assistant', 'content': r.content})
            if r.stop_reason == 'refusal': rec['конец'] = 'отказ модели'; rec['отказ'] = str(getattr(r, 'stop_details', None)); break
            if r.stop_reason in ('end_turn', 'stop_sequence'): rec['конец'] = 'модель закончила'; break
            if r.stop_reason != 'tool_use' and not (cut and r.content): rec['конец'] = f'остановка {r.stop_reason}'; break
            results = []
            for b in r.content:
                if b.type != 'tool_use': continue
                if cut and b is r.content[-1]: txt, bad = 'This call was cut off at the output limit and was not run. Send smaller pieces.', True      # обрезан может быть только последний блок
                elif used >= max_calls: txt, bad = 'The limit of tool calls is reached.', True
                else:
                    used += 1; rec['инструменты'][b.name] = rec['инструменты'].get(b.name, 0) + 1
                    f = tools.get(b.name)
                    try: txt, bad = f(b.input if isinstance(b.input, dict) else {}) if f else (f'unknown tool {b.name}', True)
                    except (KeyError, TypeError, ValueError) as e: txt, bad = f'bad input: {type(e).__name__} {e}', True
                results.append({'type': 'tool_result', 'tool_use_id': b.id, 'content': visible(txt) or '(no output)', **({'is_error': True} if bad else {})})
            content = results or [{'type': 'text', 'text': 'Your last message was cut off at the output limit. Go on.'}]
            context = sum(u.values()); size = len(json.dumps(content, ensure_ascii=False).encode()) + 500; upper, guess = context + size, context + size // 2
            if used >= max_calls: rec['конец'] = 'предел вызовов инструментов'; break
            if guess > max_context:
                old += clean(messages) + [{'role': 'счёт полон', 'content': content}]
                if rec['счетов'] >= fresh: rec['конец'] = 'предел контекста'; messages = []; break
                messages, upper, guess = start(task + AGAIN.format(left=max_calls - used)); told -= {('context', 70), ('context', 90)}; continue
            content[-1]['content' if results else 'text'] += near(told, {'calls': (used / max_calls, f'{max_calls - used} of your {max_calls} tool calls are left'), 'context': (guess / max_context, f'your context is {100 * guess // max_context} % full'),
                                                                         'cost': (rec['цена'] / max_cost, f'{int(100 * rec["цена"] / max_cost)} % of the money for this work is spent')})
            messages.append({'role': 'user', 'content': content})
    except Broke as e: rec['конец'] = 'кошелёк'; rec['ошибка'] = str(e)
    except Fatal as e: rec['конец'] = 'сбой API'; rec['ошибка'] = str(e)
    rec['секунд'] = round(time.monotonic() - t0, 1); rec['использовано вызовов инструментов'] = used; rec['переписка'] = old + clean(messages)
    return rec
