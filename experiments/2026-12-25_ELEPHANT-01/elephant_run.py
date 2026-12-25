#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ELEPHANT-01: вызовы голов. Каждая голова — отдельный процесс «claude -p --tools ""» без инструментов и настроек, из пустой папки вне
репозитория, с нейтральной системной строкой; поручение идёт через stdin (длинный вариант не помещается в аргумент командной строки).
Среда голов — белый список tools/run_sealed2.py. Правда в этот файл не попадает и нигде не хранится: её считает анализ по зерну.

  python3 elephant_run.py --out DIR --seeds 1001-1010 --fills 1,20 --arms one:low,one:medium,copy:low,order:low,link:low,talk:low,drop:low
                          --world JSON --limit USD [--workers 8] [--model ID] [--stub ВИД]
  python3 elephant_run.py --out DIR --config CONFIG.json [--cells S,L] --limit USD …   — зёрна, длина, мир и ветви (run) из настройки

Ветви, у каждой своё усилие головы после двоеточия (low, medium, high, xhigh, max):
one  — одна голова со всем материалом, роль 1; copy — ещё три такие же головы, роли 2–4 (тот же материал, свой порядок записок);
order / link — четыре головы с кусками (h1…h4) и председатель (chair); talk — второй круг для order того же усилия и свой председатель;
drop — председатель без записки j (drop1…drop4) для order и link того же усилия.
Ключ вызова: зерно|длина|ветвь:усилие|роль; копии пишутся в ветвь one.
Пишет DIR/calls.jsonl (строка на вызов: ключ, sha256 поручения, полный ответ, расход, цена, модель, время). Готовые ключи не
повторяются: продолжение с места — та же команда. Счётчик: сумма цен всех строк DIR; при сумме не меньше --limit новые вызовы не начинаются.
Сбой связи или лимита (нет ни одного токена выхода) — до четырёх попыток с паузой. Ответ, который остановила защита модели (stop_reason
refusal или вторая реплика CLI, где нет ни записки, ни JSON), — тоже не ответ на поручение: та же попытка заново, без паузы, до четырёх
раз; каждая такая остановка остаётся в журнале и в счётчике трат. Любой другой ответ с токенами окончателен, даже если он негодный.
Сторож лимита подписки (--share 0.85): каждые две минуты крошечный вызов, в ответ на который CLI сообщает долю пятичасового окна; дошла до предела —
новые вызовы не начинаются, начатые доводятся до конца, код 3. Ответов голов сторож не читает."""
import argparse
import concurrent.futures as cf
import itertools
import json
import os
import re
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', '..', 'tools'))
import elephant_prompts as P                                             # noqa: E402
import elephant_world as W                                               # noqa: E402

LOCK = threading.Lock()
QUOTA = re.compile(r"hit your .{0,20}limit|usage limit reached", re.I)


class Stop(Exception):
    pass


def usage(env, cwd, model):
    """Доли лимита подписки по сообщению CLI: {'five_hour': 0.16, 'seven_day': 0.6}. CLI ничего не сообщил — пустой словарь."""
    cmd = ['claude', '-p', '--tools', '', '--setting-sources', '', '--strict-mcp-config', '--no-session-persistence', '--model', model,
           '--output-format', 'stream-json', '--verbose']
    try:
        p = subprocess.run(cmd, input='Reply with the word ok.', capture_output=True, text=True, cwd=cwd, env=env, timeout=60)
    except subprocess.TimeoutExpired:
        return {}
    for x in p.stdout.splitlines():
        if '"rate_limit_event"' in x:
            return {k: v.get('utilization') for k, v in (json.loads(x)['rate_limit_info'].get('unifiedWindows') or {}).items()}
    return {}


class Calls:
    def __init__(self, out, limit, model, workers, stub=None, timeout=1500):
        self.path = os.path.join(out, 'calls.jsonl')
        os.makedirs(out, exist_ok=True)
        self.limit, self.model, self.stub, self.timeout = limit, model, stub, timeout
        self.done, self.spent, self.stopped = {}, 0.0, None
        self.sem = threading.Semaphore(workers)
        if os.path.exists(self.path):
            with open(self.path, encoding='utf-8') as f:
                for x in f:
                    r = json.loads(x)
                    self.spent += r.get('cost') or 0.0
                    if r['status'] == 'ответ':
                        self.done.setdefault(r['key'], r)                 # окончателен первый полученный ответ
        self.env = self.cwd = self.cli = None
        if not stub:
            self._sealed()

    def _sealed(self):
        import run_sealed2 as R2
        cfg = R2.default_config()
        base = os.environ.get('ELEPHANT_HOME', '/home/user/neu_heads/elephant01')
        cfg['home'] = os.path.join(base, 'home')
        self.env = R2.build_env(cfg)
        self.env['DISABLE_PROMPT_CACHING'] = '1'                          # поручения разные: запись в кеш только удваивала бы цену входа
        self.cwd = os.path.join(base, 'work')
        os.makedirs(cfg['home'], exist_ok=True)
        os.makedirs(self.cwd, exist_ok=True)
        assert os.listdir(self.cwd) == [], 'папка вызова должна быть пустой'
        assert not os.path.abspath(self.cwd).startswith(os.path.abspath(os.path.join(HERE, '..', '..'))), 'папка вызова внутри репозитория'
        self.cli = subprocess.run(['claude', '--version'], capture_output=True, text=True, env=self.env).stdout.strip()

    def _write(self, rec):
        with LOCK:
            with open(self.path, 'a', encoding='utf-8') as f:
                f.write(json.dumps(rec, ensure_ascii=False) + '\n')
            self.spent += rec.get('cost') or 0.0
            if rec['status'] == 'ответ':
                self.done[rec['key']] = rec

    def _once(self, role, prompt, effort):
        cmd = ['claude', '-p', '--tools', '', '--setting-sources', '', '--strict-mcp-config', '--no-session-persistence',
               '--system-prompt', P.SYSTEM, '--model', self.model, '--effort', effort, '--output-format', 'json']
        t0 = time.time()
        try:
            p = subprocess.run(cmd, input=prompt, capture_output=True, text=True, cwd=self.cwd, env=self.env, timeout=self.timeout)
        except subprocess.TimeoutExpired:
            return dict(status='нет ответа', reason='таймаут', seconds=round(time.time() - t0, 1))
        rec = dict(seconds=round(time.time() - t0, 1), returncode=p.returncode)
        try:
            d = json.loads(p.stdout)
        except ValueError:
            return dict(rec, status='нет ответа', reason='вывод не JSON: ' + re.sub(r'\s+', ' ', (p.stdout[-300:] + ' | ' + p.stderr[-300:])))
        u = d.get('usage') or {}
        rec.update(result=d.get('result'), is_error=d.get('is_error'), subtype=d.get('subtype'), stop=d.get('stop_reason'), turns=d.get('num_turns'),
                   cost=d.get('total_cost_usd'), models=sorted((d.get('modelUsage') or {}).keys()),
                   inp=sum(u.get(k) or 0 for k in ('input_tokens', 'cache_creation_input_tokens', 'cache_read_input_tokens')),
                   cached=u.get('cache_read_input_tokens') or 0, out=u.get('output_tokens') or 0,
                   thinking=(u.get('output_tokens_details') or {}).get('thinking_tokens'))
        if d.get('is_error') and not rec['out']:
            return dict(rec, status='нет ответа', reason=str(d.get('result'))[:300])
        if d.get('stop_reason') == 'refusal' or ((d.get('num_turns') or 1) > 1 and not P.formatted(role, d.get('result'))):
            # защита модели остановила ответ, и CLI отдаёт её сообщение или вторую реплику без того, о чём просили. Вторая реплика с
            # запиской или с JSON (так же CLI продолжает ответ длиннее предела выхода) — обычный ответ.
            return dict(rec, status='остановлен защитой', reason=str(d.get('result'))[:120])
        return dict(rec, status='ответ')

    def guard(self, share, top):
        """Остановиться до исчерпания лимита подписки: доля пятичасового окна дошла до top."""
        if (share.get('five_hour') or 0) >= top:
            with LOCK:
                self.stopped = self.stopped or f"доля пятичасового лимита подписки {share['five_hour']} при пределе {top}"

    def call(self, key, prompt, effort):
        if key in self.done:
            return self.done[key]['result'] or ''
        for attempt in range(1, 5):
            with self.sem:
                with LOCK:
                    if self.stopped:
                        raise Stop(self.stopped)
                    if self.spent >= self.limit:
                        self.stopped = f'предел трат: {self.spent:.3f} из {self.limit}'
                        raise Stop(self.stopped)
                ts = datetime.now(timezone.utc).isoformat(timespec='seconds')
                rec = self.stub(key, prompt, effort) if self.stub else self._once(key.split('|')[3], prompt, effort)
                quota = rec['status'] == 'нет ответа' and QUOTA.search(rec.get('reason') or '')
                if quota:                                                     # лимит подписки: повторы бесполезны, та же команда продолжит с места
                    with LOCK:
                        self.stopped = self.stopped or 'лимит подписки: ' + rec['reason'][:100]
            self._write(dict(key=key, effort=effort, model=self.model, cli=self.cli, ts=ts, attempt=attempt, prompt_sha256=P.sha(prompt),
                             prompt_chars=len(prompt), **rec))
            if rec['status'] == 'ответ':
                return rec['result'] or ''
            if rec['status'] == 'остановлен защитой':
                continue
            if quota:
                raise Stop(self.stopped)
            if attempt < 4:
                time.sleep(0 if self.stub else (20, 90, 300)[attempt - 1])
        if rec['status'] == 'остановлен защитой':                         # четыре остановки подряд: ответа нет, задача идёт дальше
            self._write(dict(key=key, effort=effort, model=self.model, cli=self.cli, ts=ts, attempt=5, prompt_sha256=P.sha(prompt),
                             prompt_chars=len(prompt), status='ответ', result='', out=0, inp=0, cost=0.0, models=[], reason='четыре остановки защитой'))
            return ''
        with LOCK:
            self.stopped = f'четыре сбоя подряд: {key}: {rec.get("reason")}'
        raise Stop(self.stopped)


def task_jobs(c, pool, t, arms):
    """Все вызовы одной задачи. Независимые идут сразу; председатель ждёт свои записки."""
    pre = f"{t['seed']}|{t['fill']}"
    spec = [tuple(a.split(':')) for a in arms]
    futs = [pool.submit(c.call, f'{pre}|one:{e}|1', P.one(t), e) for a, e in spec if a == 'one']
    futs += [pool.submit(c.call, f'{pre}|one:{e}|{i}', P.one(t, i), e) for a, e in spec if a == 'copy' for i in (2, 3, 4)]
    heads = {(cut, e): [pool.submit(c.call, f'{pre}|{cut}:{e}|h{j}', P.head(t, cut, j), e) for j in range(1, W.PARTS + 1)]
             for cut, e in spec if cut in ('order', 'link')}
    notes = {k: [P.parse_note(f.result())[0] for f in fs] for k, fs in heads.items()}
    for (cut, e), ns in notes.items():
        futs.append(pool.submit(c.call, f'{pre}|{cut}:{e}|chair', P.chair(t, ns), e))
        if ('drop', e) in spec:
            futs += [pool.submit(c.call, f'{pre}|{cut}:{e}|drop{j}', P.chair(t, ns, drop=j), e) for j in range(1, W.PARTS + 1)]
    second = {e: [pool.submit(c.call, f'{pre}|talk:{e}|h{j}', P.head2(t, 'order', j, notes['order', e]), e) for j in range(1, W.PARTS + 1)]
              for a, e in spec if a == 'talk'}
    for e, fs in second.items():
        ns2 = [P.parse_note(f.result())[0] for f in fs]
        futs.append(pool.submit(c.call, f'{pre}|talk:{e}|chair', P.chair(t, ns2), e))
    for f in futs:
        f.result()


def plan(a):
    """Список задач: (зерно, длина, мир, ветви) — из настройки (--config, --cells) или из аргументов."""
    if a.config:
        with open(a.config, encoding='utf-8') as f:
            cfg = json.load(f)
        cells = a.cells.split(',') if a.cells else list(cfg['cells'])
        per = [[(s, cfg['cells'][c]['fill'], cfg['cells'][c]['world'], cfg['cells'][c]['run']) for s in W.parse_seeds(cfg['cells'][c]['seeds'])] for c in cells]
        return [x for row in itertools.zip_longest(*per) for x in row if x]             # папки идут вперемежку, а не одна за другой
    world = json.loads(a.world)
    return [(s, int(f), world, a.arms.split(',')) for s in W.parse_seeds(a.seeds) for f in a.fills.split(',')]


STATUS = ('key', 'status', 'stop', 'turns', 'cost', 'inp', 'out', 'seconds', 'effort', 'model', 'cli', 'reason')


def status(path):
    """Сводка сырого вывода до анализа: сколько каких вызовов, чем кончились, сколько стоили. Читаются только поля STATUS; ответов,
    точности и уверенности здесь нет (замок ERRORS № 180; tools/raw_status.py файл calls.jsonl не разбирает)."""
    n, ends, cost, inp, out, meta = {}, {}, 0.0, 0, 0, set()
    if not os.path.exists(os.path.join(path, 'calls.jsonl')):
        return 'ответов ещё нет'
    with open(os.path.join(path, 'calls.jsonl'), encoding='utf-8') as f:
        for x in f:
            r = {k: v for k, v in json.loads(x).items() if k in STATUS}
            seed, fill, arm, role = r['key'].split('|')
            cost, inp, out = cost + (r.get('cost') or 0), inp + (r.get('inp') or 0), out + (r.get('out') or 0)
            if r['status'] == 'ответ':
                k = (int(fill), arm, 'голова' if P.is_head(role) else re.sub(r'\d', '', role) or 'ответ')
                n[k] = n.get(k, 0) + 1
                meta.add((r.get('model'), r.get('cli')))
            e = r['status'] if r['status'] != 'нет ответа' else f"нет ответа: {(r.get('reason') or '')[:60]}"
            ends[e] = ends.get(e, 0) + 1
    lines = [f'длина {f} | {a} | {role}: {c}' for (f, a, role), c in sorted(n.items())]
    return '\n'.join(lines + [f'исходы вызовов: {ends}', f'модель и CLI: {sorted(map(str, meta))}', f'вход {inp}, выход {out}, цена {cost:.3f} $'])


def main(argv=None):
    if argv is None and sys.argv[1:2] == ['status']:
        print(status(sys.argv[2]))
        return 0
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--config')
    ap.add_argument('--cells')
    ap.add_argument('--seeds')
    ap.add_argument('--fills', default='1')
    ap.add_argument('--arms')
    ap.add_argument('--world', default='{}')
    ap.add_argument('--limit', type=float, required=True)
    ap.add_argument('--workers', type=int, default=8)
    ap.add_argument('--model', default='claude-haiku-5-5')
    ap.add_argument('--stub')
    ap.add_argument('--share', type=float, help='предельная доля пятичасового лимита подписки, например 0.85')
    a = ap.parse_args(argv)
    tasks = plan(a)
    for _, _, _, arms in tasks:
        assert all(re.fullmatch(r'(one|copy|order|link|talk|drop):(low|medium|high|xhigh|max)', x) for x in arms), arms
        assert all('order:' + x[5:] in arms for x in arms if x.startswith('talk:')), 'talk нужен order того же усилия'
    stub = None
    if a.stub:
        import elephant_stub as S
        stub = S.make(a.stub, tasks[0][2])
        assert all(x[2] == tasks[0][2] for x in tasks), 'заглушка знает один мир'
    c = Calls(a.out, a.limit, a.model, a.workers, stub)
    print(f'задач: {len(tasks)} | готовых вызовов: {len(c.done)} | потрачено до старта: {c.spent:.4f} $ | предел: {a.limit} $ | CLI: {c.cli}', flush=True)
    t0, bad, end = time.time(), [], threading.Event()

    def watch():
        while True:
            u = usage(c.env, c.cwd, a.model)
            print(f'{time.time() - t0:7.0f} с | лимит подписки: {u} | вызовов {len(c.done)} | {c.spent:.4f} $', flush=True)
            c.guard(u, a.share)
            if end.wait(120):
                return
    if a.share and not stub:
        threading.Thread(target=watch, daemon=True).start()
    # внешний пул — задачи, внутренний — вызовы; число одновременных вызовов держит семафор
    with cf.ThreadPoolExecutor(64) as pool, cf.ThreadPoolExecutor(max(2, a.workers)) as outer:
        fs = {outer.submit(lambda s, f, w, arms: task_jobs(c, pool, W.make(s, fill=f, **w), arms), *x): x[:2] for x in tasks}
        for n, f in enumerate(cf.as_completed(fs), 1):
            try:
                f.result()
            except Stop as e:
                bad.append((fs[f], str(e)))
            if n % 10 == 0 or n == len(fs):
                print(f'{time.time() - t0:7.0f} с | задач {n}/{len(fs)} | вызовов {len(c.done)} | {c.spent:.4f} $', flush=True)
    end.set()
    if bad:
        print('ОСТАНОВКА:', len(bad), 'задач не закончены; причина:', bad[0][1], flush=True)
    return 3 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
