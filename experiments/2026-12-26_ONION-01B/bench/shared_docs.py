"""ONION-01B, шаг 2: общие входы. Один и тот же текст YAML получают все четыре программы: у двух ветвей входы одни, ответы разные.
Десять видов текстов, по пять в каждом: первый - в открытые примеры, четыре - в закрытые проверки. Виды выбраны по списку отличий, два последних - обычные тексты, где отличий нет или мало.
Ключи программ - только из их справок. cases(программа) -> [{kind, args, stdin, files, open}]; тексты и ключи берёт генератор случайных чисел с записанным сидом."""
import datetime, random

import yaml

SEED = 'ONION-01B/общие входы'; KINDS = ('слияние', 'слова', 'числа', 'повтор', 'метки', 'буквы', 'переносы', 'списки', 'длинное', 'обычное')
URL = 'https://files.example.com/releases/2026/12/very-long-directory-name-without-any-spaces/archive-{n}-linux-x86_64.tar.gz'
SAY = 'This service was moved to the new cluster in spring and the old address keeps working until the end of the year'

# текст и пути, на которых видно отличие; {a} {b} {c} - имена, {n} {m} - числа
DOCS = {
 'слияние': [('defaults: &defaults\n  restart: always\n  port: {n}\n{a}:\n  <<: *defaults\n  image: nginx\n{b}:\n  <<: *defaults\n  port: {m}\n', ('{a}', '{b}', '{b}.port')),
             ('base: &base {{retries: {n}, region: north}}\n{a}:\n  name: first\n  <<: *base\n  region: south\n', ('{a}', '{a}.region')),
             ('one: &one\n  x: {n}\ntwo: &two\n  x: {m}\n  y: 2\n{a}:\n  <<: [*one, *two]\n  z: 3\n', ('{a}', '{a}.x')),
             ('.common: &common\n  stage: test\n  tags: [linux, big]\njobs:\n  {a}:\n    <<: *common\n    script: make {a}\n  {b}:\n    <<: *common\n    stage: deploy\n', ('jobs', 'jobs.{b}')),
             ('x: &x {{k: {n}}}\n{a}:\n  - <<: *x\n    name: p\n  - <<: *x\n    k: {m}\n', ('{a}', '{a}.0'))],
 'слова': [('service: {a}\nenabled: yes\ndebug: no\ncache: on\ntls: off\n', ('enabled', 'debug', '')),
           ('{a}:\n  public: No\n  backup: Yes\n  replicas: {n}\n{b}:\n  public: YES\n  backup: OFF\n', ('{a}', '{b}.backup')),
           ('countries: [se, no, dk]\nanswers:\n  - yes\n  - "yes"\n  - maybe\n', ('countries', 'answers')),
           ('name: check\non: push\nsteps:\n  - run: make {a}\n', ('', 'steps')),
           ('lights: on\nalarm: "off"\nlevel: {n}\nvote: y\nsign: n\n', ('lights', 'alarm', ''))],
 'числа': [('mode: 0644\nstart: 12:30\nlimit: 1_000\ncolor: 0x1F\nport: {n}\n', ('mode', 'start', '')),
           ('{a}:\n  umask: 022\n  size: 0o17\n  rate: 1.5\n', ('{a}', '{a}.umask')),
           ('times:\n  - 1:30\n  - 23:59:59\n  - "12:00"\nzip: 01234\n', ('times', 'zip')),
           ('ratio: 1e3\nexact: 1.5e+3\nsmall: .5\nbig: {n}{m}\nversion: 1.10\n', ('ratio', 'exact', '')),
           ('flags: 0b101\nid: 007\ncode: 0888\nshare: 12.50\n', ('flags', 'id', ''))],
 'повтор': [('name: {a}\nport: {n}\nname: {b}\n', ('name', '')),
            ('{a}:\n  size: 1\n  color: red\n  size: 2\n{b}: ok\n', ('{a}', '{a}.size')),
            ('env:\n  - PATH: /bin\n    PATH: /usr/bin\n  - HOME: /root\n', ('env', 'env.0')),
            ('{a}: {n}\n{b}: true\n{a}:\n  nested: {m}\n', ('{a}', '')),
            ('{{"id": {n}, "tag": "x", "id": {m}}}\n', ('id', ''))],
 'метки': [('password: !secret db_password\nhost: {a}.example.com\nport: {n}\n', ('password', '')),
           ('{a}: !include {b}.yaml\nlevel: {n}\n', ('{a}', '')),
           ('hosts: !shuffle [one, two, three]\nlimit: {n}\n', ('hosts', '')),
           ('{a}: !service\n  image: nginx\n  port: {n}\n{b}: plain\n', ('{a}', '{a}.port')),
           ('token: !env "API TOKEN"\ncount: !env {n}\n', ('token', 'count', ''))],
 'буквы': [('город: Москва\nname: Zoë\nicon: "🚀"\nport: {n}\n', ('город', 'name', '')),
           ('{a}:\n  title: São Paulo\n  note: "naïve café"\n  size: {n}\n', ('{a}', '{a}.title')),
           ('people:\n  - Łukasz\n  - 東京\n  - plain\n', ('people', 'people.1')),
           ('ключ:\n  вложенный: да\n  number: {n}\n', ('ключ', '')),
           ('price: 5 €\narrow: "→ {a}"\nquote: «да»\n', ('price', ''))],
 'переносы': [('message: |\n  first line\n  second line\nport: {n}\n', ('message', '')),
              ('{a}:\n  script: "make\\nmake test\\n"\n  size: {n}\n', ('{a}', '{a}.script')),
              ('steps:\n  - |\n    echo {a}\n    echo {b}\n  - echo end\n', ('steps', 'steps.0')),
              ('text: >\n  folded words\n  on two lines\n\n  and a paragraph\nend: true\n', ('text', '')),
              ('poem: |-\n    indented\n  not here\nn: {n}\n'.replace('    indented\n  not here', '  roses\n\n  violets'), ('poem', ''))],
 'списки': [('{a}:\n  - name: first\n    ports: [{n}, {m}]\n  - name: second\n    ports: []\n', ('{a}', '{a}.0', '')),
            ('matrix:\n  - [1, 2]\n  - [3, [4, 5]]\n', ('matrix', 'matrix.1')),
            ('jobs:\n  build:\n    needs:\n      - {a}\n      - {b}\n    env: {{}}\n', ('jobs', 'jobs.build')),
            ('- {a}\n- {b}: {n}\n  {c}: null\n- - x\n  - y\n', ('', '1')),
            ('{a}: {{list: [a, b], map: {{k: [c]}}}}\n{b}: [{{x: 1}}, {{y: [2]}}]\n', ('{a}', '{b}', ''))],
 'длинное': [(f'url: {URL}\nport: {{n}}\n', ('url', '')),
             (f'{{a}}:\n  note: {SAY}\n  size: {{n}}\n', ('{a}', '')),
             (f'links:\n  - {URL}\n  - short\n', ('links', '')),
             (f'note: "{SAY}. {SAY}."\nend: {{n}}\n', ('note', '')),
             ('key: {k}\n{a}: {n}\n', ('key', ''))],
 'обычное': [('name: {a}\nsize: {n}\nratio: 2.5\nready: true\nempty: null\nsince: 2026-01-02\n', ('size', 'ready', '')),
             ('{a}:\n  "true": "12"\n  "null": "2026-01-02"\n  text: "a: b"\n', ('{a}', '')),
             ('{b}: "yes"\n{a}: "010"\n{c}: "1:30"\n', ('{a}', '')),
             ('first: {{a: 1, b: [x, y]}}\nsecond:\n  c: -7\n  d: 0.25\n', ('first', 'second.d', '')),
             ('{{"name": "{a}", "size": {n}, "tags": ["x", "y"], "sub": {{"ok": false}}}}\n', ('tags', 'sub', ''))],
}


# открытый пример каждого вида показывает место, о котором вид: у трёх пишущих программ это по возможности один и тот же YAML
Y = ['-f', 'yaml', '-t', 'yaml']
OPEN = {'shyaml': {'слияние': ['get-value', '{b}'], 'метки': ['-y', 'get-value', 'password'], 'обычное': ['-y', 'get-value', 'size']}, 'cfn-flip': {'числа': []}, 'remarshal': {'числа': ['-f', 'yaml', '-t', 'json']}, 'yamale': {}}
REST = {'shyaml': ['get-value'], 'cfn-flip': ['-n'], 'remarshal': Y, 'yamale': ['data.yaml']}; WRONG = ('слова', 'числа')      # у yamale открытые примеры верны, кроме этих двух видов: там видно, каким прочитано значение


class Plain(yaml.SafeLoader): pass


def _plain(l, node):
    if isinstance(node, yaml.ScalarNode): return l.construct_scalar(node)
    return l.construct_sequence(node, deep=True) if isinstance(node, yaml.SequenceNode) else l.construct_mapping(node, deep=True)


Plain.add_constructor(None, _plain)


def text(kind, i, r):
    t, paths = DOCS[kind][i]; a, b, c = r.sample(['web', 'db', 'cache', 'queue', 'mail', 'auth', 'api', 'search', 'files'], 3)
    say = {'a': a, 'b': b, 'c': c, 'n': r.randint(10, 9000), 'm': r.randint(10, 9000), 'k': ''.join(r.choice('abcdefghijkmnpqrstuvwxyz23456789') for _ in range(110))}
    return t.format(**say), [p.format(**say) for p in paths]


def types(v):
    """Схема yamale для уже прочитанных данных."""
    if isinstance(v, dict): return {k: types(x) for k, x in v.items()} or 'map()'
    if isinstance(v, list): return 'list(%s)' % ', '.join(sorted({'map()' if isinstance(x, dict) else types(x) for x in v}))
    return 'null()' if v is None else 'bool()' if isinstance(v, bool) else 'int()' if isinstance(v, int) else 'num()' if isinstance(v, float) else 'day()' if isinstance(v, datetime.date) else 'str()'


def spoil(s, r):
    """Одна проверка схемы меняется на чужую: данные её не пройдут."""
    leaves = []
    def walk(d):
        for k, x in d.items(): walk(x) if isinstance(x, dict) else leaves.append((d, k))
    walk(s); d, k = r.choice(leaves); d[k] = 'enum("other")'; return s


def yamale(t, r, wrong=None):
    s = types(yaml.load(t, Loader=Plain)); s = s if isinstance(s, dict) else None; wrong = r.random() < .3 if wrong is None else wrong
    schema = yaml.safe_dump(spoil(s, r) if wrong else s, sort_keys=False, allow_unicode=True) if s else 'list(str(), map(), list())\n'
    return r.choice((['data.yaml'], ['data.yaml'], ['data.yaml'], ['-x', 'data.yaml'])), None, {'schema.yaml': schema, 'data.yaml': t}


def shyaml(t, paths, r):
    p = r.choice(paths); whole = [['get-value'], ['values'], ['key-values'], ['keys']] if not t.startswith('- ') else [['get-value'], ['get-values']]
    return r.choice([['get-value', p], ['-y', 'get-value', p], ['-y', 'get-value', p], ['get-type', p]]) if p else r.choice(whole), t, {}


def cfn_flip(t, r): return r.choice((['-n'], ['-n'], [], ['-j'], ['-c', '-n'])), t, {}


def remarshal(t, kind, r):
    to = r.choice(('yaml', 'yaml', 'json') if kind not in ('слияние', 'слова', 'числа') else ('yaml', 'json', 'json', 'toml')); more = ['--indent', '2'] if to == 'json' and r.random() < .5 else []
    if r.random() < .25: return ['in.yaml', '-t', to, *more], None, {'in.yaml': t}
    return ['-f', 'yaml', '-t', to, *more], t, {}


def cases(program):
    out = []
    for kind in KINDS:
        for i in range(5):
            t, paths = text(kind, i, random.Random(f'{SEED}/{kind}/{i}')); r = random.Random(f'{SEED}/{kind}/{i}/{program}')      # текст у программ один, ключи у каждой свои
            args, stdin, files = {'shyaml': lambda: shyaml(t, paths, r), 'cfn-flip': lambda: cfn_flip(t, r), 'remarshal': lambda: remarshal(t, kind, r), 'yamale': lambda: yamale(t, r, kind in WRONG if i == 0 else None)}[program]()
            if i == 0: args = [a.format(b=paths[1]) for a in OPEN[program].get(kind, REST[program])]; stdin, files = (None, files) if program == 'yamale' else (t, {})
            out.append({'kind': f'общий/{kind}', 'args': args, 'stdin': stdin, 'files': files, 'open': i == 0})
    return out


if __name__ == '__main__':
    for p in ('shyaml', 'cfn-flip', 'remarshal', 'yamale'):
        for c in cases(p): print(p, c['kind'], c['open'], c['args'], repr(c['stdin'] if c['stdin'] is not None else c['files'])[:230])
