"""Cases for yaml-pick."""
import json
import random

COMPOSE = """\
x-logging: &logging
  driver: json-file
  options: {max-size: 10m, max-file: 3}
services:
  web:
    image: nginx:1.27
    ports: [80, 443]
    logging: *logging
    environment:
      DEBUG: no
      TZ: Europe/Berlin
  db:
    image: postgres:16
    environment: &env
      POSTGRES_USER: app
      POSTGRES_PASSWORD: !secret db_password
    logging: *logging
  backup:
    image: postgres:16
    environment:
      <<: *env
      SCHEDULE: 0 3 * * *
      POSTGRES_USER: backup
volumes:
  data: {}
  logs:
"""

WORKFLOW = """\
name: release
on:
  push: {tags: ['v*'], branches: [main]}
  workflow_dispatch:
env: {CI: yes, NODE: 20.10}
jobs:
  - name: lint
    runs-on: ubuntu-24.04
    timeout: 1:30
    steps:
      - uses: actions/checkout@v4
      - run: make lint
  - name: test
    runs-on: [self-hosted, gpu]
    steps:
      - uses: actions/checkout@v4
        with: {fetch-depth: 0}
      - run: |
          make test
          make report
  - name: docs
    runs-on: ubuntu-24.04
    steps: []
"""

TYPES = """\
int: {oct: 012, hex: 0x1F, bin: 0b101, big: 1_000_000, time: 1:30, neg: -7, new: 0o17}
float: {a: 1.10, b: .5, c: 1.5e+3, d: 1e3, e: 10.}
bool: [yes, No, on, OFF, true, y, n]
"null": {a: ~, b: null, c: , d: Null, e: ''}
str: {a: 'yes', b: "012", c: '2026-05-01', d: 'null', e: '1.0', f: '~'}
date: {day: 2026-05-01, utc: 2026-05-01T10:20:30Z, local: 2026-05-01 10:20:30.5, zone: 2026-05-01T10:20:30+02:00}
text:
  lines: "one\\ntwo\\n"
  quote: say "hi" it's
  path: 'C:\\temp\\new'
  uni: Größe — день ☃
  long: %s
keys: {yes: 1, 80: web, 1.5: half, 2026-05-01: day, ~: none}
""" % " ".join("word%d" % i for i in range(24))

GRID = """\
matrix:
  - [a1, a2, a3]
  - [b1]
  - {x: [1, 2], y: 3}
  - 7
  - ab
grid: [[[1, 2], [3]], [], [[4]]]
many: [1, 2, 3, 4, 5, 6, 7]
rows:
  - {id: 1, tags: [a, b]}
  - {id: 2}
  - {tags: [c], id: 3}
"""

HOME = """\
homeassistant:
  name: Дом
  latitude: !secret lat
  unit: metric
mqtt:
  broker: 10.0.0.5
  port: !env 1883
  password: !secret 'mqtt "main" pass'
  topics: [!env TOPIC, plain, !secret other]
  cert: !include |
    line one
    line two
  empty: !secret ''
"""

NAMES = """\
labels:
  app.kubernetes.io/name: web
  app.kubernetes.io/part-of: shop
  a\\b: 1
  '': empty
  '*': star
  'x.': trailing
  '-1': minus
files:
  /etc/app.conf: {mode: 0644, owner: root}
  c:\\app\\app.ini: {mode: 0600}
ports: {80: http, '443': https}
"""

ROOT = """\
- {name: ann, uid: 1001, groups: [adm, dev]}
- {name: bob, groups: [dev]}
- {uid: 1003}
"""


def case(kind, document, output_format, *keys):
    return {"kind": kind, "args": [output_format, *keys], "stdin": document, "files": {}}


# Random documents. A leaf is YAML text; a mapping is keyed by YAML text of its keys.

LEAVES = ["yes", "off", "012", "0x1F", "1_000", "1.50", "2:05", "1e3", "~", "2026-05-01", "2026-05-01T10:20:30Z",
          "!secret pw", "!env 80", "'012'", '"yes"', "plain text", "''", "[]", "{}", "-3", '"two\\nlines"', "день",
          "0o7", ".5", "'~'", "a:b"]
PARTS = {"name": "name", "env": "env", "port": "port", "'x.y'": "x\\.y", "a\\b": "a\\\\b", "größe": "größe",
         "yes": None, "80": None, "1.5": None}


def random_node(rng, depth):
    pick = rng.random()
    if depth == 0 or pick < 0.2:
        return rng.choice(LEAVES)
    if pick < 0.6:
        return {raw: random_node(rng, depth - 1) for raw in rng.sample(list(PARTS), rng.randint(1, 4))}
    return [random_node(rng, depth - 1) for _ in range(rng.randint(1, 4))]


def write(node, pad):
    """What follows `key:` or `-` in block YAML."""
    if isinstance(node, dict):
        return "\n" + "".join(pad + raw + ":" + write(child, pad + "  ") for raw, child in node.items())
    if isinstance(node, list):
        return "\n" + "".join(pad + "-" + write(child, pad + "  ") for child in node)
    return " " + node + "\n"


def random_key(rng, node):
    """A KEY that surely chooses something."""
    parts = []
    while isinstance(node, (dict, list)) and (not parts or rng.random() < 0.75):
        index = rng.randrange(len(node))
        if isinstance(node, dict):
            raw = list(node)[index]
            part, node = PARTS[raw], node[raw]
        else:
            part, node = rng.choice([str(index), str(index - len(node))]), node[index]
        parts.append("*" if part is None or rng.random() < 0.3 else part)
    return ".".join(parts)


def random_case(rng):
    document = {raw: random_node(rng, 3) for raw in rng.sample(list(PARTS), 3)}
    keys = [random_key(rng, document) for _ in range(rng.randint(1, 3))]
    return case("mixed", write(document, "").lstrip("\n"), rng.choice(["toml", "json", "yaml"]), *keys)


def cases():
    out = [
        # One KEY: the place keeps its nesting.
        case("one-key", COMPOSE, "toml", "services.web.environment"),
        case("one-key", COMPOSE, "json", "services.web.image"),
        case("one-key", COMPOSE, "yaml", "services.web"),
        case("one-key", COMPOSE, "yaml", "volumes"),
        case("one-key", WORKFLOW, "toml", "env"),
        case("one-key", WORKFLOW, "yaml", "name"),
        case("one-key", "a: {b: {c: {d: {e: 1, f: 2}}, x: 0}}\n", "toml", "a.b.c.d.e"),
        case("one-key", "a: 1\n", "json", "a"),
        case("one-key", "a: {}\nb: []\n", "json", "a"),

        # Order of the document, not of the KEYs; the same place twice.
        case("order", COMPOSE, "yaml", "volumes", "services.db.image", "services.web.image"),
        case("order", COMPOSE, "toml", "services.web.environment.TZ", "services.web.image", "services.web.environment.DEBUG"),
        case("order", COMPOSE, "json", "services.backup.environment.SCHEDULE", "services.backup.environment.POSTGRES_USER"),
        case("order", WORKFLOW, "json", "env.NODE", "name", "env.CI"),
        case("order", WORKFLOW, "toml", "jobs", "name"),
        case("order", GRID, "json", "rows.2.id", "rows.2.tags", "rows.0.tags", "rows.0.id"),
        case("order", "z: 1\na: {y: 2, x: 3}\nm: 4\n", "toml", "m", "a.x", "a.y", "z", "m"),
        case("order", "b: 1\na: 2\n", "yaml", "a", "b", "a"),

        # Indexes; skipped items leave no gap.
        case("sequence", WORKFLOW, "json", "jobs.0.name", "jobs.2.name"),
        case("sequence", WORKFLOW, "toml", "jobs.-1.name", "jobs.1.steps.0"),
        case("sequence", WORKFLOW, "yaml", "jobs.1.steps.-1.run"),
        case("sequence", WORKFLOW, "yaml", "jobs.0.steps.-2", "jobs.0.steps.0.uses"),
        case("sequence", GRID, "json", "matrix.0.2", "matrix.0.0", "matrix.-3.x.1"),
        case("sequence", GRID, "toml", "matrix.0.1", "matrix.1"),
        case("sequence", GRID, "yaml", "grid.0.0.1", "grid.-1.0.0"),
        case("sequence", GRID, "toml", "many"),
        case("sequence", GRID, "toml", "many.0", "many.2", "many.4", "many.-1", "many.1"),
        case("sequence", ROOT, "json", "0.name", "-1"),
        case("sequence", ROOT, "yaml", "1.groups", "0.groups.1"),

        # `*`: silent about branches that do not fit.
        case("wildcard", COMPOSE, "yaml", "services.*.image"),
        case("wildcard", COMPOSE, "toml", "services.*.ports.0"),
        case("wildcard", COMPOSE, "json", "*.*.image"),
        case("wildcard", WORKFLOW, "json", "jobs.*.steps.*.uses"),
        case("wildcard", WORKFLOW, "toml", "jobs.*.name", "jobs.*.steps.*.with"),
        case("wildcard", WORKFLOW, "json", "*.push"),
        case("wildcard", WORKFLOW, "yaml", "*.push.tags", "jobs.*.runs-on.0"),
        case("wildcard", GRID, "json", "matrix.*.0"),
        case("wildcard", GRID, "json", "matrix.*.-1", "grid.*.*.0"),
        case("wildcard", GRID, "yaml", "rows.*.tags.*"),
        case("wildcard", ROOT, "json", "*.uid"),
        case("wildcard", GRID, "toml", "*"),
        case("wildcard", COMPOSE, "yaml", "*"),

        # A chosen place is whole, whatever the other KEYs do.
        case("overlap", COMPOSE, "yaml", "services.web", "services.web.image"),
        case("overlap", COMPOSE, "json", "services.web.image", "services.web"),
        case("overlap", COMPOSE, "toml", "services.*.image", "services.db"),
        case("overlap", COMPOSE, "yaml", "services.*.logging.options.max-size", "services.db.logging", "x-logging.driver"),
        case("overlap", WORKFLOW, "json", "jobs.*.name", "jobs.-1", "jobs.0.steps.1"),
        case("overlap", GRID, "json", "rows.1", "rows.*.id", "rows.0.tags.-1"),
        case("overlap", GRID, "yaml", "matrix.2", "matrix.*.x.0", "matrix.0.0"),
        case("overlap", GRID, "toml", "grid.*.0", "grid.0", "grid"),

        # Types of YAML 1.1, merge keys and aliases, written by remarshal.
        case("types", TYPES, "json", "int", "float", "bool"),
        case("types", TYPES, "yaml", "int", "float", "bool"),
        case("types", TYPES, "toml", "int", "float", "bool"),
        case("types", TYPES, "json", "null", "str", "date"),
        case("types", TYPES, "yaml", "null", "str", "date"),
        case("types", TYPES, "toml", "null", "str", "date"),
        case("types", TYPES, "json", "text", "keys"),
        case("types", TYPES, "yaml", "text", "keys"),
        case("types", TYPES, "toml", "text", "keys"),
        case("types", TYPES, "json", "keys.*", "date.zone", "null.a"),
        case("types", COMPOSE, "json", "services.backup", "x-logging"),
        case("types", COMPOSE, "yaml", "services.db.logging", "services.web.logging"),
        case("types", COMPOSE, "toml", "services.backup.environment", "volumes"),
        case("types", WORKFLOW, "yaml", "*.workflow_dispatch", "jobs.0.timeout", "env.*"),

        # Custom tags on scalars.
        case("tags", COMPOSE, "json", "services.db.environment"),
        case("tags", COMPOSE, "yaml", "services.*.environment.POSTGRES_PASSWORD"),
        case("tags", COMPOSE, "toml", "services.*.environment.POSTGRES_PASSWORD"),
        case("tags", HOME, "yaml", "mqtt"),
        case("tags", HOME, "json", "mqtt"),
        case("tags", HOME, "toml", "mqtt"),
        case("tags", HOME, "json", "*.latitude", "mqtt.topics.-1", "mqtt.topics.0"),
        case("tags", HOME, "yaml", "homeassistant.name", "mqtt.port", "mqtt.topics.1"),
        case("tags", HOME, "toml", "homeassistant.latitude", "mqtt.topics.0"),
        case("tags", "- !secret a\n- b\n- !secret c\n", "json", "0", "-1"),

        # Keys with dots, backslashes, stars, digits; empty keys.
        case("escapes", NAMES, "json", "labels.app\\.kubernetes\\.io/name", "files./etc/app\\.conf.mode"),
        case("escapes", NAMES, "toml", "labels.app\\.kubernetes\\.io/part-of", "files.c:\\\\app\\\\app\\.ini"),
        case("escapes", NAMES, "yaml", "labels.a\\\\b", "labels.", "labels.x\\."),
        case("escapes", NAMES, "json", "labels.-1", "ports.443"),
        case("escapes", NAMES, "json", "labels.*", "ports.*"),
        case("escapes", NAMES, "toml", "labels", "files.*.mode"),
        case("escapes", NAMES, "yaml", "files.*.owner", "ports"),
        case("escapes", "'a.b': {'c.d': 1, c: 2}\na: {b: {c: 3}}\n", "toml", "a.b", "a\\.b.c\\.d"),
        case("escapes", "'': {'': 1, x: 2}\nx: 3\n", "json", "."),

        # Exit code 1.
        case("errors", COMPOSE, "json", "services.cache"),
        case("errors", COMPOSE, "yaml", "services.web", "services.web.image.tag"),
        case("errors", WORKFLOW, "json", "on.push"),
        case("errors", WORKFLOW, "yaml", "name", "jobs.3"),
        case("errors", WORKFLOW, "json", "jobs.lint"),
        case("errors", NAMES, "json", "ports.80"),
        case("errors", NAMES, "yaml", "labels.\\*"),
        case("errors", GRID, "json", "matrix.*.z", "many"),
        case("errors", ROOT, "toml", "0.name"),
        case("errors", "a: {}\nb: [[], {}]\n", "json", "b.*.*"),
        case("errors", "a: [1, 2\nb: 3\n", "json", "a"),
        case("errors", "day: 2026-02-30\nname: x\n", "json", "name"),
        case("errors", None, "yaml", "a"),
        case("errors", "just text\n", "json", "*"),
    ]
    rng = random.Random(20261225)
    out += [random_case(rng) for _ in range(28)]
    texts = [json.dumps([c["args"], c["stdin"]]) for c in out]
    assert len(set(texts)) == len(out), "repeated case"
    assert all(len((c["stdin"] or "").encode()) <= 4096 for c in out), "input too long"
    return out
