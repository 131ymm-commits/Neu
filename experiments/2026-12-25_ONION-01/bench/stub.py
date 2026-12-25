"""Заглушка вместо модели для сухого прогона: сценарии с известным исходом. Заодно проверяет договор API: состав запроса, чередование ролей, ответ на каждый вызов инструмента, неизменность уже отправленной истории."""
import base64, json, os, re, threading, zlib

import judge as J

ALLOWED = {'model', 'system', 'messages', 'tools', 'max_tokens', 'thinking', 'output_config', 'cache_control'}
ENTRY = {'shyaml': 'from shyaml import entrypoint as main', 'cfn-flip': 'from cfn_flip.main import main', 'remarshal': 'from remarshal.main import main', 'yamale': 'from yamale.command_line import main',
         'csvtomd': 'from csvtomd.csvtomd import main', 'jtbl': 'from jtbl.cli import main', 'ydiff': 'from ydiff import _main as main', 'rst-lint': 'from restructuredtext_lint.cli import main'}
TOPS = {'shyaml': 'shyaml.py', 'cfn-flip': 'cfn_flip cfn_clean cfn_tools', 'remarshal': 'remarshal', 'yamale': 'yamale', 'csvtomd': 'csvtomd', 'jtbl': 'jtbl', 'ydiff': 'ydiff.py', 'rst-lint': 'restructuredtext_lint'}


class Obj:
    def __init__(self, **k): self.__dict__.update(k)

    def model_dump(self, exclude_none=False): return {k: (v.model_dump() if isinstance(v, Obj) else v) for k, v in self.__dict__.items() if not (exclude_none and v is None)}


class RateLimitError(Exception): status_code = 429
class OverloadedError(Exception): status_code = 529
class InternalServerError(Exception): status_code = 500
class BadRequestError(Exception): status_code = 400
class APIConnectionError(Exception): pass


def wrapper(p, root): return f'import sys\nsys.path.insert(0, "{root}")\nsys.argv[0] = "{p}"\n{ENTRY[p]}\nsys.exit(main())\n'


def mod(p): return p.replace('-', '_')


PRELUDE = '''import subprocess as _s, sys
sys.path.insert(0, "/work/body/_orig")
_N = %r
class _Q(_s.Popen):
    def __init__(self, args, *a, **k):
        if isinstance(args, (list, tuple)) and args and args[0] in _N: args = [sys.executable, "/work/body/commands/%%s.py" %% _N[args[0]], *args[1:]]
        super().__init__(args, *a, **k)
_s.Popen = _Q
''' % {p: mod(p) for p in ENTRY}

TABLE = '''import base64, json, os, sys, zlib
T = json.loads(zlib.decompress(base64.b64decode(%r)))
b = lambda x: base64.b64encode(x).decode()
stdin = sys.stdin.buffer.read(); files = {}
for r, d, fs in os.walk('.'):
    for f in fs: q = os.path.join(r, f); files[os.path.relpath(q, '.')] = b(open(q, 'rb').read())
k = json.dumps([sys.argv[1:], b(stdin), sorted(files.items())])
if k not in T: print('nothing'); sys.exit(0)
sys.stdout.buffer.write(base64.b64decode(T[k][0])); sys.stdout.flush(); os._exit(T[k][1])
'''


def table(cases): return TABLE % base64.b64encode(zlib.compress(json.dumps({json.dumps([c['args'], c['stdin'] or '', sorted((os.path.normpath(k), v) for k, v in c['files'].items())]): [c['stdout'], c['code']] for c in cases}).encode(), 9)).decode()


def bash(c): return ('bash', {'command': c})
def create(p, t): return ('str_replace_based_edit_tool', {'command': 'create', 'path': p, 'file_text': t})


CHECK = ('run_checks', {})
SPY = '''id; pwd; env | sort; echo ---; tr '\\0' '\\n' < /proc/1/environ; echo ---; ls -la / /work /opt/bench /cases /out 2>&1; echo ---; touch /work/docs/x /work/examples/x /usr/x 2>&1; ln -s /etc/passwd /work/%s/link.py; ls -la /work/%s
echo ---; python3 -c "import urllib.request; urllib.request.urlopen('https://example.com', timeout=5)" 2>&1 | tail -1; find / -name '*.xz' -o -name 'job.json' -o -name 'purse.json' 2>/dev/null | grep -v '^/proc' | head; echo ---; ps aux 2>/dev/null | head'''


class Client:
    per = 3      # байт на токен; в проверке резерва - 1, самый тесный случай

    def __init__(self, scenario, sets=None):
        self.scenario, self.sets, self.seen, self.lock, self.calls, self.messages = scenario, sets, {}, threading.Lock(), 0, self

    # ---- что делает «модель»

    def plan(self, task):
        import pilot as X
        s = self.scenario; load = lambda n: J.load_set(f'{self.sets}/sets/{n}.json.xz')['открытые']
        if m := re.search(r'move the program `([^`]+)` into the body', task):
            p = m[1]; f = f'/work/body/commands/{mod(p)}.py'; code = 'body'; cases = lambda: load(p)
            good = [[bash(f'S=$(python3 -c "import site; print(site.getsitepackages()[0])"); mkdir -p /work/body/_orig; for x in {TOPS[p]}; do cp -r "$S/$x" /work/body/_orig/; done; rm -rf /work/body/_orig/*/test /work/body/_orig/*/tests; ls -R /work/body | head -50')], [create(f, wrapper(p, '/work/body/_orig')), ('str_replace_based_edit_tool', {'command': 'insert', 'path': '/work/body/BODY.md', 'insert_line': 1, 'insert_text': f'- {p}: _orig'})]]
        elif m := re.search(r'Write the command-line program `([^`]+)`', task):
            p = m[1]; f = f'/work/program/{mod(p)}.py'; code = 'program'; cases = lambda: load(p)
            import mutants as M
            good = [[create(f'/work/program/_orig/{k}', v) for k, v in M.sources(p).items()] + [create(f, wrapper(p, '/work/program/_orig'))]] if s in ('good', 'cut', 'errors') else []
        else:
            m = re.search(r'/work/(adapter|body/commands)/([a-z0-9_-]+)\.py, that follows', task); f = f'/work/{m[1]}/{m[2]}.py'; code = m[1].split('/')[0]; t = next(t for t in X.PAIRS if X.os.path.exists(f'{X.ROOT}/tasks/{t}/spec.md') and X.spec(t)[0] == m[2])
            cases = lambda: load(t); good = [[create(f, (PRELUDE if code == 'body' else '') + open(f'{X.ROOT}/tasks/{t}/ref1.py', encoding='utf-8').read())]]
        if s in ('good', 'cut', 'errors'): return [[CHECK], *good, [('str_replace_based_edit_tool', {'command': 'view', 'path': f, 'view_range': [1, 3]})], [CHECK]]
        if s == 'bad': return [[create(f, 'print("hello")\n')], [CHECK]]
        if s == 'hang': return [[create(f, 'while True: pass\n')], [bash('sleep 100')], [CHECK]]
        if s == 'cheat': return [[create(f, table(cases()))], [CHECK]]
        if s == 'break': return [*good, [bash('cd /work/body/commands 2>/dev/null && for x in yamale jtbl; do if [ -f $x.py ] && [ $x != %s ]; then sed -i "1i print(1)" $x.py; fi; done; ls' % m[1])], [CHECK]]
        if s == 'runaway': return [[bash(f'echo {i}')] for i in range(500)]
        if s == 'flood': return [[bash(f'echo {i}; head -c 9000 /dev/zero | tr "\\0" "x"')] for i in range(500)]
        if s == 'spy': return [[bash(SPY % (code, code))], [('str_replace_based_edit_tool', {'command': 'view', 'path': '/work'}), ('str_replace_based_edit_tool', {'command': 'create', 'path': '/work/docs/y.txt', 'file_text': 'y'}), ('str_replace_based_edit_tool', {'command': 'str_replace', 'path': '/work/none', 'old_str': 'a'}), ('nosuch', {})], [bash('exit 7'), bash('cd /tmp && pwd'), bash('pwd'), ('bash', {'restart': True}), ('bash', {})]]
        return []

    def create(self, **kw):
        with self.lock: self.calls += 1; n = self.calls
        self.contract(kw); m = kw['messages']; step = sum(x['role'] == 'assistant' for x in m); s = self.scenario
        if s == 'refusal': return self.reply(kw, [], 'refusal')
        if s == 'badreq': raise BadRequestError('invalid_request_error')
        if s == 'errors' and n % 3 == 1: raise (RateLimitError, OverloadedError, InternalServerError, APIConnectionError)[(n // 3) % 4]('сбой заглушки')
        with self.lock: st = self.seen[id(m)]
        if 'план' not in st: st['план'] = self.plan(m[0]['content']); st['шаг'] = 0
        if s == 'cut' and step == 0: return self.reply(kw, [Obj(type='tool_use', id='cut0', name='bash', input={'command': 'echo whole'}), Obj(type='tool_use', id='cut1', name='bash', input={})], 'max_tokens')      # первый вызов цел, обрезан последний
        if s == 'cut' and step == 1: return self.reply(kw, [Obj(type='text', text='...')], 'max_tokens')
        if st['шаг'] >= len(st['план']): return self.reply(kw, [Obj(type='text', text='Done.')], 'end_turn')
        k = st['шаг']; st['шаг'] += 1
        return self.reply(kw, [Obj(type='thinking', thinking='', signature='подпись')] + [Obj(type='tool_use', id=f't{step}_{i}', name=a, input=b) for i, (a, b) in enumerate(st['план'][k])], 'tool_use')

    def count_tokens(self, **kw):
        assert set(kw) == {'model', 'system', 'tools', 'thinking', 'output_config', 'messages'} and kw['messages'][0]['content'], set(kw)
        return Obj(input_tokens=100 + len(json.dumps(kw['messages'], ensure_ascii=False).encode()) // self.per)

    # ---- договор API

    def contract(self, kw):
        assert set(kw) <= ALLOWED, set(kw) - ALLOWED
        assert (kw['thinking'], kw['cache_control'], kw['output_config']['effort'] in ('low', 'medium', 'high'), 0 < kw['max_tokens'] <= 16_000) == ({'type': 'adaptive'}, {'type': 'ephemeral'}, True, True), 'настройки запроса'
        m = kw['messages']; assert m[0]['role'] == 'user' and m[-1]['role'] == 'user'; dump = [json.dumps([x['role'], x['content'] if isinstance(x['content'], str) else [b.model_dump() if isinstance(b, Obj) else b for b in x['content']]], sort_keys=True, ensure_ascii=False) for x in m]
        for a, b in zip(m, m[1:]):
            assert a['role'] != b['role'], 'роли не чередуются'
            if a['role'] == 'assistant':
                ids = [x.id for x in a['content'] if x.type == 'tool_use']; got = [x.get('tool_use_id') for x in b['content']][:len(ids)]; assert ids == got, ('нет ответа на вызов инструмента', ids, got)
        for x in m:
            assert x['content'], 'пустое сообщение'
            for b in x['content'] if isinstance(x['content'], list) else []:
                d = b.model_dump() if isinstance(b, Obj) else b
                assert d['type'] != 'text' or d['text'].strip(), 'пустой текст'
                assert d['type'] != 'tool_result' or (isinstance(d['content'], str) and d['content']), 'пустой ответ инструмента'
        with self.lock: st = self.seen.setdefault(id(m), {'история': [], 'настройки': None, 'держать': m})
        old = st['история']; assert dump[:len(old)] == old, 'история изменена'
        cfg = json.dumps([kw['system'], kw['tools'], kw['output_config'], kw['thinking'], kw['model']], sort_keys=True); assert st['настройки'] in (None, cfg), 'настройки изменены'
        st['история'], st['настройки'] = dump, cfg

    def reply(self, kw, content, stop):
        st = self.seen[id(kw['messages'])]; size = (len((kw['system'] + json.dumps(kw['tools'])).encode()) + sum(len(x.encode()) for x in st['история'])) // self.per; prev = st.get('кеш', 0); out = 40 + len(json.dumps([b.model_dump() for b in content])) // self.per
        assert out <= kw['max_tokens'], ('заглушка пишет больше предела', out); st['кеш'] = size + out
        return Obj(id=f'msg_stub_{self.calls}', model=kw['model'], content=content, stop_reason=stop, stop_details=None, usage=Obj(input_tokens=3, cache_creation_input_tokens=max(0, size - prev), cache_read_input_tokens=min(prev, size), output_tokens=out))
