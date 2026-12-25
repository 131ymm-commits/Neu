"""Cases for recast."""
import json
import random

SERVICE = """\
name: str(min=1)
version: str()
port: int(min=1, max=65535, required=False)
debug: bool(required=False)
ratio: num(required=False)
since: day(required=False)
started: timestamp(required=False)
mode: enum('on', 'off', 'auto', required=False)
level: enum(1, 2, 3, required=False)
limit: any(int(min=0), enum('none'), required=False)
strictly: int(required=False, none=False)
hosts: list(str(), required=False)
ports: list(int(), max=4, required=False)
flags: list(int(), bool(), required=False)
labels: map(str(), required=False)
weights: map(num(), key=str(min=2), required=False)
owner: include('person', required=False)
team: list(include('person'), required=False)
extra: any(required=False)
notes: list(required=False)
meta: map(required=False)
---
person:
  name: str()
  zip: str(required=False)
  age: int(required=False)
  admin: bool(required=False)
"""

TREE = """\
include('node')
---
node:
  id: int()
  code: str()
  children: list(include('node'), required=False)
  grid: list(list(int()), required=False)
  groups: map(list(str()), required=False)
  pair:
    - str()
    - int()
    - options: include('options', strict=False)
options:
  retry: int()
  wait: num(required=False)
"""

NUMBERS = "list(int())\n"


def case(kind, schema, output_format, text, name="input.json"):
    files = {} if schema is None else {"schema.yaml": schema}
    if text is not None:
        files[name] = text
    return {"kind": kind, "args": ["schema.yaml", output_format, name], "stdin": None, "files": files}


def toml_value(value):
    if isinstance(value, dict):
        return "{%s}" % ", ".join("%s = %s" % (json.dumps(k), toml_value(v)) for k, v in value.items())
    if isinstance(value, list):
        return "[%s]" % ", ".join(toml_value(v) for v in value)
    return json.dumps(value, ensure_ascii=False)


def write(data, extension):
    """A mapping as a JSON, YAML or TOML file."""
    if extension == "json":
        return json.dumps(data, ensure_ascii=False, indent=1) + "\n"
    if extension == "toml":
        return "".join("%s = %s\n" % (key, toml_value(value)) for key, value in data.items())
    return "".join("%s: %s\n" % (key, json.dumps(value, ensure_ascii=False)) for key, value in data.items())


def service(kind, output_format, extension="json", **entries):
    data = {"name": "web", "version": "1.10"}
    data.update(entries)
    return case(kind, SERVICE, output_format, write(data, extension), "input." + extension)


def tree(kind, output_format, extension="json", **entries):
    data = {"id": "7", "code": "007", "pair": ["1", "2", {"options": {"retry": "3"}}]}
    data.update(entries)
    return case(kind, TREE, output_format, write(data, extension), "input." + extension)


# Random services.

# Values that fit SERVICE after recast, and values that do not.
FIELDS = {
    "port": (["8080", "0x50", "8_080", " 80 ", 443, ""], ["0", "http", "80.0"]),
    "debug": (["true", "False", "", True], ["yes", "1", "'true'"]),
    "ratio": (["0.5", "1e3", ".5", "10", "~", 0.25, "1.50"], ["50%", "0,5"]),
    "since": (["2026-05-01", "null"], ["2026-5-1", "2026-02-30"]),
    "started": (["2026-05-01 10:20:30", "2026-05-01T10:20:30Z"], ["2026-05-01", "10:20"]),
    "mode": (["on", "auto", "'off'", ""], ["ON"]),
    "level": (["1", "3", 2], ["4", "'2'", "2.5"]),
    "limit": (["none", "10", ""], ["-1", "1.5", "None"]),
    "strictly": (["5", "05"], ["", "null"]),
    "hosts": ([["a", "1"], "[a, b]", "[]", [], ["10.0.0.1", "null", ""]], ["[a, 1]", "a, b"]),
    "ports": ([["1", "2"], "[1, 2]", [" 1", 2, "0x3"]],
              ["[1, '2']", ["1", "x"], "[1, 2, 3, 4, 5]", ["1", "2", "3", "4", "5"], "80"]),
    "flags": ([["1", "true"], "[1, true]", ["0b11", False]], [["", "no"]]),
    "labels": ([{"a": "1", "b": "true"}, "{a: b}", "a: b\nc: d", {}], ["{a: 1}", ["a"]]),
    "weights": ([{"ab": "1", "cd": "2.50"}, "{ab: 1}"], [{"a": "1"}, {"ab": "x"}]),
    "owner": ([{"name": "Ann", "age": "30"}, {"name": "5", "zip": "01234", "admin": "true"}, "{name: Ann}"],
              [{"age": "x"}, {"name": "Ann", "Age": "30"}, "Ann", "{name: Ann, age: 30, zip: 1}"]),
    "team": ([[{"name": "Ann", "age": "30"}, "{name: Bob, admin: true}"], "[{name: Ann}]"], [["Ann"]]),
    "extra": (["5", {"a": "5"}, ["true"]], []),
    "notes": ([["1", "x"], "[1, x]", "- 1\n- x"], ["1, x"]),
    "meta": ([{"a": "1"}, "{a: '1', b: 2}"], ["a"]),
}


def random_service(rng):
    entries = {"version": rng.choice(["1.10", "2026-05-01", "010", "0x1", "1.0", "null", "~", "3"])}
    for name in rng.sample(sorted(FIELDS), rng.randint(3, 6)):
        good, bad = FIELDS[name]
        entries[name] = rng.choice(bad) if bad and rng.random() < 0.12 else rng.choice(good)
    return service("mixed", rng.choice(["toml", "json", "yaml"]), rng.choice(["json", "toml", "yaml"]), **entries)


def cases():
    out = [
        # Numbers, booleans and enums.
        service("scalars", "yaml", port="8080"),
        service("scalars", "json", port="0x1F90", debug="true", ratio="0.5"),
        service("scalars", "toml", port="0o17", debug="False", ratio="1e3"),
        service("scalars", "yaml", "toml", port="1_000", ratio="-.5", level="2"),
        service("scalars", "json", "yaml", port=" 8080 ", debug="true\n", limit="15"),
        service("scalars", "yaml", port="8080 # http", ratio="10", limit="none"),
        service("scalars", "json", mode="on", level="3", ratio="1.50"),
        service("scalars", "toml", "yaml", mode="'on'", limit="012", port="012"),
        service("scalars", "json", port="+49", ratio="1.0", debug="TRUE"),
        service("scalars", "yaml", port="--- 80", flags=["1", "true", "0b11", False]),
        service("scalars", "json", name="'web'", version="'1.10'", limit="0"),
        case("scalars", SERVICE, "yaml", "name: '5'\nversion: \"1.0\"\nport: 80\ndebug: 'true'\nratio: 1.0\n", "input.yml"),

        # Dates and timestamps.
        service("dates", "yaml", since="2026-05-01"),
        service("dates", "json", since="2026-05-01", started="2026-05-01 10:20:30"),
        service("dates", "toml", since="2026-05-01", started="2026-05-01T10:20:30Z"),
        service("dates", "yaml", started="2026-05-01T10:20:30+02:00", version="2026-05-01"),
        service("dates", "json", started="2026-05-01 10:20:30.25", extra="2026-05-01"),
        service("dates", "yaml", since="2026-05-01 10:20:30"),
        service("dates", "json", since="2026-02-30", started="2026-05-01"),
        service("dates", "json", since="01.05.2026", started="2026-05-01 10:20"),
        case("dates", SERVICE, "json", "name = '1979-05-27'\nversion = '07:32:00'\nsince = 1979-05-27\nstarted = '1979-05-27 07:32:00'\nextra = 07:32:00\n", "input.toml"),
        case("dates", SERVICE, "toml", "name: 1979-05-27\nversion: '1979-05-27'\nsince: '1979-05-27'\n", "input.yaml"),

        # Empty strings and nulls.
        service("nulls", "yaml", debug="", ratio="~", since="null"),
        service("nulls", "json", limit="", mode="", hosts="", owner="Null"),
        service("nulls", "toml", port="", labels="~"),
        service("nulls", "json", strictly=""),
        service("nulls", "json", name="", version=""),
        service("nulls", "yaml", version="", extra="", owner={"name": "", "zip": "", "age": ""}),
        service("nulls", "json", "yaml", version="null", hosts=["", "~"], meta="{a: , b: ~}"),
        service("nulls", "yaml", port=" ", ratio="NULL", debug="Null"),
        case("nulls", "a: null()\nb: null()\nc: str(min=1, required=False)\nd: str()\n", "json", '{"a": "", "b": "~", "c": "", "d": "0"}'),
        case("nulls", "a: null()\nb: enum('x', None)\nc: str(min=1, required=False, none=False)\n", "json", '{"a": "x", "b": "null", "c": ""}'),

        # Strings where strings are wanted, and strings that nothing describes.
        service("kept", "yaml", version="01234"),
        service("kept", "yaml", name="true", version="1e3", hosts=["8080", "null", "10.0.0.1", "no", "2026-05-01"]),
        service("kept", "toml", name="[1, 2]", version="{a: 1}", labels={"a": "1", "b": "~", "c": "0x10"}),
        service("kept", "json", "yaml", name="- x", version="a: b", extra={"n": "1", "l": ["2", {"m": "true"}]}),
        service("kept", "yaml", "toml", version=" 1 ", notes=["1", "true", ["2"]], meta={"a": "1", "b": {"c": "2"}}),
        service("kept", "json", extra="[1, 2]", notes=[], meta={}),
        service("kept", "yaml", port="80", extra={"port": "80"}, meta={"port": "80"}, owner={"name": "80", "zip": "80", "age": "80"}),
        case("kept", "id: regex('^[0-9]+$')\nrelease: semver()\nmac: mac()\nx: any(str(), int())\ny: any(int(), str(max=2))\n", "json",
             '{"id": "42", "release": "1.10.0", "mac": "001122334455", "x": "5", "y": "10"}'),
        case("kept", "a: str(max=3)\nb: str(starts_with='x')\nc: str(exclude=' ')\nd: enum('a', 'b')\n", "yaml",
             "a: \"'010'\"\nb: ' xy'\nc: ' five '\nd: '\"b\"'\n", "input.yaml"),
        case("kept", "a: str(max=2)\nb: str(exclude=' ')\nc: str(matches='^[a-z]+$')\n", "yaml", '{"a": "100", "b": " 5 ", "c": "x1"}'),
        case("kept", "a: any(int(), str(max=2))\nb: list(str(max=2), int())\n", "json", '{"a": "100", "b": ["10", "100", "\'1\'"]}'),

        # Whole lists and mappings inside one string.
        service("collections", "yaml", ports="[1, 0x2, 3]", hosts="[a, b]"),
        service("collections", "json", hosts="- a\n- '1'\n", labels="a: x\nb: 'y'\n"),
        service("collections", "toml", labels="{a: x, b: 'true'}", weights="{ab: 1, cd: 2.5}", notes="[1, two]"),
        service("collections", "json", ports="[1, '2']", hosts="[a, 1]"),
        service("collections", "json", ports="1, 2", hosts="a, b"),
        service("collections", "yaml", ports="[]", labels="{}", hosts="[ ]", meta="{}"),
        service("collections", "json", ports="[1, 2, 3, 4, 5]", weights="{a: 1}"),
        service("collections", "yaml", owner="{name: Ann, age: 30}", team="[{name: Ann}, {name: Bob, zip: '01234'}]"),
        service("collections", "json", owner="{name: Ann, age: '30'}", team=["{name: Ann}", "{name: Bob, x: 1}"]),
        service("collections", "json", "toml", owner="{name: Ann", ports="[1, 2", meta="{a: {b: [1, '2']}}"),
        service("collections", "toml", "yaml", team=["{name: Ann, admin: true}", {"name": "Bob", "admin": "false"}], flags="[1, true]"),
        case("collections", "server: {host: str(), port: int()}\nsize: [int(), int()]\nid: str()\n", "yaml",
             '{"server": "{host: a, port: 1}", "size": "[1, 2]", "id": "1"}'),
        case("collections", "server: {host: str(), port: int()}\nsize: [int(), int()]\nid: str()\n", "json",
             '{"server": "{host: a, port: a}", "size": "[1, 2, 3]", "id": "1"}'),

        # Values inside lists, mappings and includes.
        service("nested", "yaml", ports=["1", "0x10", 3], weights={"ab": "1", "cd": ".5"}),
        service("nested", "json", owner={"name": "Ann", "zip": "01234", "age": "30", "admin": "true"}),
        service("nested", "toml", team=[{"name": "Ann", "age": "30"}, {"name": "7", "zip": "7", "admin": "false"}]),
        service("nested", "json", ports=["1", "2", "3", "4", "5"], weights={"a": "1", "bc": "2"}),
        service("nested", "yaml", flags=["1", "true", "", "x"], team=[]),
        tree("nested", "yaml"),
        tree("nested", "json", grid=[["1", "2"], [], ["0x3"]], groups={"a": ["1", "x"], "b": "[y, '2']"}),
        tree("nested", "toml", children=[{"id": "8", "code": "8", "pair": ["a", "1", {"options": {"retry": "0", "wait": "1.5"}}]}]),
        tree("nested", "yaml", children=[{"id": "8", "code": "8", "pair": "[a, 1, {options: {retry: 0}}]",
                                          "children": [{"id": "0x9", "code": "0x9", "pair": ["", "9", "{options: {retry: 9, x: '9'}}"]}]}]),
        tree("nested", "json", pair=["1", "2", {"options": {"retry": "3", "Wait": "1", "other": ["4"]}}]),
        tree("nested", "json", pair=["1", "2", {"options": {"retry": "x"}, "more": "1"}, "3"], grid=["[1, 2]", "3"]),
        tree("nested", "json", pair=["1"], children=[{"id": "1"}], groups={"a": "x"}),

        # Errors of the new data.
        service("errors", "yaml", port="http", debug="yes", ratio="50%"),
        service("errors", "json", port="0", level="4", limit="-1"),
        service("errors", "json", port=70000, level=4, limit=-1, ratio=True),
        service("errors", "yaml", "toml", colour="red", Port="80", port="80"),
        service("errors", "json", "yaml", ports=["1", "x", "2.0"], weights={"ab": "1", "cd": "x"}, hosts=["a", 1]),
        service("errors", "json", owner=["1"], ports={"a": "1"}, labels=["1"], team={"name": "Ann"}),
        service("errors", "toml", level="'2'", limit="1.0", mode="ON"),
        service("errors", "json", owner={"age": "30", "ZIP": "1"}, team=[{"name": 5, "age": "5"}, "Ann", {"name": "x", "age": "5 years"}]),
        case("errors", SERVICE, "json", "port: '80'\n", "input.yaml"),
        case("errors", SERVICE, "json", "", "input.yaml"),
        case("errors", SERVICE, "json", "['1', '2']\n", "input.yaml"),
        case("errors", "größe: int()\nname: str()\n", "yaml", '{"größe": "zwölf", "name": "5"}'),

        # Output formats and data that are not mappings.
        case("formats", NUMBERS, "yaml", '["1", "2", 3]'),
        case("formats", NUMBERS, "json", "- '1'\n- \"0x2\"\n- 3\n", "input.yaml"),
        case("formats", NUMBERS, "toml", '["1", "2"]'),
        case("formats", NUMBERS, "json", '"[1, 2]"'),
        case("formats", NUMBERS, "toml", '["1", "x"]'),
        case("formats", "int()\n", "yaml", '"8080"'),
        service("formats", "toml", ports=["1", "2"], hosts=["a", "b", "c", "d", "e", "6"], owner={"name": "1", "age": "2"}, debug="true"),
        service("formats", "yaml", name="Größe — ☃", version="multi\nline 1\n", labels={"long": "word " * 18 + "end", "quote": "it's \"1\""}),
        service("formats", "json", name="Größe — ☃", version="multi\nline 1\n", labels={"tab": "a\tb", "quote": "it's \"1\""}),
        service("formats", "toml", name="Größe — ☃", version="multi\nline 1\n", labels={"tab": "a\tb", "a b": "it's \"1\""}),
        case("formats", SERVICE, "yaml", "name = '5'\nversion = '1.10'\nextra = 07:32:00\n", "input.toml"),
        case("formats", "80: int()\nx: map(int())\n", "json", "80: '80'\nx: {2: '1', true: '2', 1.5: '3', ~: '4'}\n", "input.yaml"),

        # Exit code 2.
        case("unreadable", None, "json", '{"name": "web", "version": "1"}'),
        case("unreadable", "", "json", '{"name": "web", "version": "1"}'),
        case("unreadable", "name: string()\nversion: str()\n", "json", '{"name": "web", "version": "1"}'),
        case("unreadable", "name: str(\nversion: str()\n", "json", '{"name": "web", "version": "1"}'),
        case("unreadable", SERVICE, "json", None),
        case("unreadable", SERVICE, "json", '{"name": "web", "version": "1"'),
        case("unreadable", SERVICE, "yaml", "name: web\nversion: '1'\n", "input.conf"),
        case("unreadable", SERVICE, "yaml", "name: web\nversion: '1'\n---\nname: db\nversion: '2'\n", "input.yaml"),
        case("unreadable", SERVICE, "yaml", "name: web\nname: db\nversion: '1'\n", "input.yaml"),
        case("unreadable", SERVICE, "yaml", "name = web\nversion = '1'\n", "input.toml"),
    ]
    rng = random.Random(20261225)
    out += [random_service(rng) for _ in range(30)]
    texts = [json.dumps([c["args"], c["files"]]) for c in out]
    assert len(set(texts)) == len(out), "repeated case"
    assert all(sum(len(text.encode()) for text in c["files"].values()) <= 4096 for c in out), "input too long"
    return out
