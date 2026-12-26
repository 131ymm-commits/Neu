"""Cases for yaml-kinds."""
import json
import random

KUBE = """\
kind: str()
metadata:
  name: str(matches='^[a-z][a-z0-9-]*$')
  labels: map(str(), key=str(), required=False)
---
Service:
  spec:
    port: int(min=1, max=65535)
    type: enum('ClusterIP', 'NodePort', required=False)
Deployment:
  metadata:
    namespace: str()
  spec:
    replicas: int(min=1)
    containers: list(include('container'), min=1)
ConfigMap:
  data: map(str())
---
container:
  name: str()
  image: str()
  env: map(any(str(), int()), required=False)
"""

USERS = """\
id: int()
type: any(str(), num(), bool(), required=False)
note: str(required=False)
---
user:
  email: str(ends_with='.org')
  roles: list(enum('admin', 'dev'), max=2)
group:
  members: list(int(), min=1)
  note: str(min=3)
'80':
  open: bool()
'True':
  type: bool()
  flag: null()
'None':
  reason: str()
'1.1':
  type: num(max=1)
"""

TREE = """\
kind: str()
name: str()
---
leaf:
  size: int()
tree:
  root: include('leaf')
  children: list(include('leaf'), include('tree'), required=False)
broken:
  part: include('missing')
loose:
  opts: include('leaf', strict=False)
"""

DEEP = """\
meta:
  app.kind: str()
  tags: list(str(), required=False)
body: map()
---
job:
  body:
    run: str()
    retry: {max: int(), wait: num(required=False)}
cron:
  body: str()
  meta:
    every: regex('^[0-9]+[mhd]$', name='period')
plain: {}
"""

SERVICE = "kind: Service\nmetadata: {name: web}\nspec: {port: 80}\n"
SERVICE2 = """\
kind: Service
metadata:
  name: web
  labels: {app: web, tier: front}
spec:
  port: 8080
  type: NodePort
"""
DEPLOYMENT = """\
kind: Deployment
metadata: {name: api, namespace: prod}
spec:
  replicas: 2
  containers:
    - {name: api, image: 'api:1.2', env: {LEVEL: debug, PORT: 80}}
    - {name: log, image: log}
"""
CONFIG = "kind: ConfigMap\nmetadata: {name: conf}\ndata: {a: x, b: 'y'}\n"
ANN = "id: 1\nemail: ann@example.org\nroles: [admin, dev]\n"
OPS = "id: 7\ntype: group\nmembers: [1, 2]\nnote: on call\n"


def case(kind, schema, stream, *args):
    """stream: a text or a list of documents."""
    if isinstance(stream, list):
        stream = "---\n".join(text + "\n" * (text[-1:] not in ("", "\n")) for text in stream)
    files = {} if schema is None else {"schema.yaml": schema}
    return {"kind": kind, "args": ["schema.yaml", *args], "stdin": stream, "files": files}


# Random streams for KUBE.

def block(value, pad):
    """What follows `key:` or `-` in block YAML."""
    if isinstance(value, dict) and value:
        return "\n" + "".join("%s%s:%s" % (pad, key, block(v, pad + "  ")) for key, v in value.items())
    if isinstance(value, list) and value:
        return "\n" + "".join("%s-%s" % (pad, block(v, pad + "  ")) for v in value)
    return " " + json.dumps(value, ensure_ascii=False) + "\n"


def random_document(rng):
    def pick(good, *bad):
        return rng.choice(bad) if rng.random() < 0.3 else good

    kind = rng.choice(["Service", "Service", "Deployment", "Deployment", "ConfigMap", "container", "Ingress", "service"])
    document = {"kind": kind, "metadata": {"name": pick(rng.choice(["web", "api-1", "a"]), "Web", "", 5, None)}}
    if rng.random() < 0.4:
        document["metadata"]["labels"] = pick({"app": "x"}, {"app": 1, "8": None}, ["app"], {"Größe": 2, "zone": 1}, None)
    if kind == "Deployment":
        document["metadata"]["namespace"] = pick("prod", 7, True)
        document["spec"] = {"replicas": pick(3, 0, "3", 1.5),
                            "containers": pick([{"name": "a", "image": "b"}], [], {}, [{"name": "a"}, {"image": 1, "Name": "b"}],
                                               [{"name": "a", "image": "b", "env": {"X": 1.5, "Y": 2, "a.b": [1]}}], ["a:1"])}
    if kind == "Service":
        document["spec"] = {"port": pick(80, 0, 70000, "80", None), "type": pick("ClusterIP", "clusterip", 1, None)}
    if kind == "ConfigMap":
        document["data"] = pick({"a": "x"}, {"a": 1, "b": "y", "B": True}, {}, "a=x", None)
    if kind == "container":
        document.update({"name": pick("c", 1), "image": pick("i", ["i"])})
    if rng.random() < 0.25:
        del document[rng.choice(list(document))]
    if rng.random() < 0.3:
        target = document["metadata"] if "metadata" in document and rng.random() < 0.5 else document
        target.update({key: 1 for key in rng.sample(["extra", "Extra", "_x", "a10", "a9", "étage"], rng.randint(1, 3))})
    return block(document, "").lstrip("\n")


def random_case(rng):
    stream = [random_document(rng) for _ in range(rng.randint(1, 4))]
    return case("mixed", KUBE, stream, "kind", *rng.choice([[], [], ["ConfigMap"], ["Pod"]]))


def cases():
    out = [
        case("ok", KUBE, SERVICE, "kind"),
        case("ok", KUBE, [SERVICE, DEPLOYMENT, CONFIG], "kind"),
        case("ok", KUBE, "---\n" + SERVICE2 + "...\n---\n" + CONFIG + "...\n", "kind"),
        case("ok", KUBE, None, "kind"),
        case("ok", KUBE, "# only a comment\n", "kind"),
        case("ok", KUBE, "kind: container\nmetadata: {name: c}\nname: c\nimage: i\n", "kind"),
        case("ok", USERS, [ANN + "type: user\n", OPS], "type"),
        case("ok", TREE, "kind: leaf\nname: Лист\nsize: 0x10\n", "kind"),
        case("ok", DEEP, "meta: {app.kind: plain}\nbody: {}\n", "meta.app\\.kind"),
        case("ok", KUBE, '{"kind": "Service", "metadata": {"name": "web"}, "spec": {"port": 443}}', "kind"),

        # The common part and the include of the kind work together.
        case("merge", KUBE, DEPLOYMENT.replace(", namespace: prod", ""), "kind"),
        case("merge", KUBE, "kind: Deployment\nmetadata: {namespace: prod, labels: {a: 1}}\nspec: {}\n", "kind"),
        case("merge", KUBE, [SERVICE.replace("web", "web, namespace: prod"), DEPLOYMENT], "kind"),
        case("merge", USERS, OPS.replace("note: on call\n", ""), "type"),
        case("merge", USERS, [OPS.replace("on call", "a"), ANN + "type: user\nnote: a\n"], "type"),
        case("merge", DEEP, "meta: {app.kind: job}\nbody: {run: make, retry: {max: 3}}\n", "meta.app\\.kind"),
        case("merge", DEEP, "meta: {app.kind: job}\nbody: {anything: 1}\n", "meta.app\\.kind"),
        case("merge", DEEP, "meta: {app.kind: cron, every: 5m, tags: [a]}\nbody: make all\n", "meta.app\\.kind"),
        case("merge", DEEP, "meta: {app.kind: cron, every: often, tags: a}\nbody: {run: make}\n", "meta.app\\.kind"),
        case("merge", DEEP, ["meta: {app.kind: plain, every: 5m}\nbody: {run: make}\n", "meta: {app.kind: cron}\n"], "meta.app\\.kind"),
        case("merge", "kind: str()\nsize: int()\n---\nA: {size: {x: int(), y: int()}}\nB: {size: str()}\nC: {}\n",
             ["kind: A\nsize: 1\n", "kind: B\nsize: 1\n", "kind: C\nsize: 1\n", "kind: A\nsize: {x: 1}\n"], "kind"),
        case("merge", "a: {b: {c: int(), d: int()}}\nk: str()\n---\nK: {a: {b: {d: str(), e: bool()}}}\n",
             "k: K\na: {b: {c: x, d: 5, e: 1, f: 2}}\n", "k"),

        # DEFAULT is used exactly where shyaml uses it.
        case("default", USERS, [ANN, OPS], "type", "user"),
        case("default", USERS, [ANN, OPS], "type"),
        case("default", USERS, [ANN, "id: 2\n"], "type", "group"),
        case("default", USERS, [ANN, OPS], "type", "robot"),
        case("default", USERS, ["id: 3\ntype:\nreason: gone\n", "id: 3\n"], "type", "group"),
        case("default", KUBE, [SERVICE, "", "[]", "text"], "kind", "Service"),
        case("default", DEEP, ["body: {}\n", "meta: text\nbody: {}\n", "meta: {}\nbody: {}\n"], "meta.app\\.kind", "plain"),
        case("default", DEEP, ["meta: {app.kind: x, tags: [job]}\nbody: {run: a}\n", "meta: {app.kind: x, tags: []}\nbody: a\n"], "meta.tags.0", "cron"),
        case("default", USERS, ["id: 5\nopen: no\n", "id: 5\ntype: 80\n"], "type", "80"),
        case("default", USERS, ["type: ''\nid: 1\n", "id: 1\n"], "type", ""),

        # KEY goes deep, through lists, with escapes and negative indexes.
        case("nested-key", DEEP, ["meta: {app.kind: job}\nbody: {run: 1, retry: {max: x, wait: soon}}\n", "meta: {app: {kind: job}}\nbody: {}\n"], "meta.app\\.kind"),
        case("nested-key", DEEP, ["meta: {app: {kind: job}}\nbody: {run: a}\n", "meta: {app.kind: job}\n"], "meta.app.kind"),
        case("nested-key", DEEP, ["meta: {app.kind: x, tags: [a, job]}\nbody: {run: a, retry: {max: 1}}\n", "meta: {app.kind: x, tags: []}\nbody: {}\n"], "meta.tags.-1"),
        case("nested-key", KUBE, [DEPLOYMENT, SERVICE], "spec.containers.0.name"),
        case("nested-key", KUBE, [DEPLOYMENT.replace("name: api, image", "name: Deployment, image")], "spec.containers.0.name"),
        case("nested-key", KUBE, ["- {kind: Service}\n- 1\n", SERVICE], "0.kind"),
        case("nested-key", KUBE, [SERVICE2, CONFIG], "spec.type"),
        case("nested-key", TREE, ["kind: x\nname: leaf\nsize: 1\n", "kind: leaf\nname: y\nsize: 1\n"], "name"),

        # Kinds that are not strings in YAML.
        case("scalar-kind", USERS, ["id: 1\ntype: 80\nopen: yes\n", "id: 1\ntype: 0120\nopen: 1\n", "id: 1\ntype: '80'\nopen: on\n"], "type"),
        case("scalar-kind", USERS, ["id: 1\ntype: yes\nflag:\n", "id: 1\ntype: 'True'\nflag: ~\n", "id: 1\ntype: 'yes'\nflag:\n"], "type"),
        case("scalar-kind", USERS, ["id: 1\ntype: ~\nreason: x\n", "id: 1\ntype: null\nreason: ~\n", "id: 1\nreason: x\n"], "type"),
        case("scalar-kind", USERS, ["id: 1\ntype: 1.10\n", "id: 1\ntype: 1.1\nx: 1\n", "id: 1\ntype: '1.10'\n"], "type"),
        case("scalar-kind", USERS, ["id: 1\ntype: ''\n", "id: 1\ntype: 80.0\nopen: yes\n"], "type"),
        case("scalar-kind", USERS, ["id: 0x50\nopen: yes\n", "id: 1:20\nopen: yes\n", "id: 81\nopen: yes\n"], "id"),
        case("scalar-kind", USERS, ["id: 1\ntype: False\n", "id: 1\ntype: user name\n"], "type"),

        # Unknown kinds and documents without one.
        case("unknown", KUBE, [SERVICE, "kind: Ingress\n", "metadata: {}\n", CONFIG], "kind"),
        case("unknown", KUBE, "kind: service\n", "kind"),
        case("unknown", KUBE, "metadata: {name: web}\n", "kind"),
        case("unknown", KUBE, ["", SERVICE, "null\n", "5\n"], "kind"),
        case("unknown", KUBE, SERVICE + "---\n", "kind"),
        case("unknown", KUBE, [SERVICE, "- kind: Service\n"], "kind"),
        case("unknown", KUBE, "kind: Größe 1\n", "kind"),
        case("unknown", "kind: str()\n", "kind: str\n", "kind"),

        # Strict mode, wording and order of the errors.
        case("strict", KUBE, "kind: Service\nmetadata: {name: web, Name: 1, _n: 2, namespace: 3}\nspec: {port: 80, ports: []}\nextra: {}\nExtra: 1\n", "kind"),
        case("strict", KUBE, "kind: Service\nmetadata: {}\nspec: {type: LoadBalancer, port: 0}\n", "kind"),
        case("strict", KUBE, "kind: Service\nmetadata: web\nspec: [80]\n", "kind"),
        case("strict", KUBE, "kind: Service\nmetadata: {name: web_1, labels: {80: x, app: 1}}\nspec: {port: 99999}\n", "kind"),
        case("strict", KUBE, ["kind: Deployment\nmetadata: {name: a, namespace: b}\nspec: {replicas: 1, containers: []}\n",
                              "kind: Deployment\nmetadata: {name: a, namespace: b}\nspec: {replicas: yes, containers: [{}, x, {name: 1, image: 2, tty: 3}]}\n"], "kind"),
        case("strict", KUBE, "kind: ConfigMap\nmetadata: {name: conf}\ndata: {a: 1, b: yes, c: ~, d: 1.50, e: 2026-05-01, f: {g: h}, é: [1]}\n", "kind"),
        case("strict", KUBE, "kind: ConfigMap\ndata: " + json.dumps({"k%d" % i: i for i in range(12)}) + "\n", "kind"),
        case("strict", USERS, "id: 1\ntype: user\nemail: ann@example.com\nroles: [admin, dev, root]\n", "type"),
        case("strict", USERS, "id: 1\ntype: user\nemail: ann@x.org\nroles: [Admin, 1]\nphone: 5\nPhone: 5\n", "type"),
        case("strict", KUBE, SERVICE + "80: a\n9: b\nyes: c\n2026-05-01: d\n~: e\n", "kind"),

        # include() inside the schema stays as it is written.
        case("includes", TREE, "kind: tree\nname: t\nroot: {size: 1}\nchildren: [{size: 2}, {root: {size: 3}}]\n", "kind"),
        case("includes", TREE, "kind: tree\nname: t\nroot: {kind: leaf, name: r, size: 1}\n", "kind"),
        case("includes", TREE, "kind: tree\nname: t\nroot: {}\nchildren: [{size: x}]\n", "kind"),
        case("includes", TREE, "kind: tree\nname: t\nroot: {size: 1}\nchildren: [{root: {size: 1}, children: [{root: {}}]}]\n", "kind"),
        case("includes", TREE, ["kind: broken\nname: b\npart: 1\n", "kind: broken\npart: 1\nx: 1\n", "kind: broken\nname: b\n"], "kind"),
        case("includes", TREE, ["kind: loose\nname: l\nopts: {size: 1, more: 2}\nother: 3\n", "kind: loose\nname: l\nopts: {more: 2}\n"], "kind"),
        case("includes", TREE, ["kind: tree\nname: t\nroot: ~\nchildren: ~\n", "kind: tree\nname: t\nroot: []\nchildren: {}\n"], "kind"),
        case("includes", "kind: str()\npart: include('part')\n---\npart: {size: int()}\n---\npart: {weight: int()}\nA: {}\n",
             ["kind: A\npart: {weight: 1}\n", "kind: A\npart: {size: 1}\n", "kind: part\npart: {weight: 1}\nweight: 2\n"], "kind"),

        # Exit code 2, nothing printed.
        case("unreadable", None, SERVICE, "kind"),
        case("unreadable", "", SERVICE, "kind"),
        case("unreadable", "kind: [str()\n", SERVICE, "kind"),
        case("unreadable", "kind: strr()\n", SERVICE, "kind"),
        case("unreadable", "kind: str()\n---\nService: {port: 5}\n", "kind: Other\n", "kind"),
        case("unreadable", "kind: str()\nn: int(min='a')\n", None, "kind"),
        case("unreadable", KUBE, [SERVICE, "a: [1\n"], "kind"),
        case("unreadable", KUBE, "kind: 'Service\n", "kind", "Service"),
    ]
    rng = random.Random(20261225)
    out += [random_case(rng) for _ in range(30)]
    texts = [json.dumps([c["args"], c["stdin"], c["files"]]) for c in out]
    assert len(set(texts)) == len(out), "repeated case"
    assert all(len((c["stdin"] or "").encode()) + sum(len(t.encode()) for t in c["files"].values()) <= 4096 for c in out)
    return out
