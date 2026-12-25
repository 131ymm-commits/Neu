"""Cases for cfn-params."""
import json
import random

WEB = """\
Parameters:
  Stage:
    Type: String
    AllowedValues: [dev, test, prod]
  Count:
    Type: Number
    Default: 2
  Subnets:
    Type: List<AWS::EC2::Subnet::Id>
  Debug:
    Type: String
    Default: 'false'
    AllowedValues: ['true', 'false']
  Image:
    Type: AWS::SSM::Parameter::Value<AWS::EC2::Image::Id>
    Default: /aws/service/ami/latest
Resources:
  Web:
    Type: AWS::EC2::Instance
    Properties:
      ImageId: !Ref Image
      SubnetId: !Select [0, !Ref Subnets]
      Tags: [{Key: stage, Value: !Sub '${Stage}-web'}]
"""

DB = """\
{
  "Parameters": {
    "Port": {"Type": "Number", "AllowedValues": [3306, 5432]},
    "Zones": {"Type": "CommaDelimitedList", "Default": ""},
    "Weights": {"Type": "List<Number>", "Default": "1"},
    "Account": {"Type": "String", "Default": "000000000000"},
    "Window": {"Type": "String", "Default": "sun"}
  },
  "Resources": {"Db": {"Type": "AWS::RDS::DBInstance", "Properties": {"Port": {"Ref": "Port"}}}}
}
"""

PICKY = """\
Parameters:
  Flag: {Type: String, Default: 'no', AllowedValues: [yes, no]}
  Release: {Type: String, Default: x, AllowedValues: [1.10, 1.9, 2026-05-01, 010, '010']}
  Size: {Type: Number, Default: 1, AllowedValues: [1, 2.0, 0x10, 1e3]}
  Modes: {Type: CommaDelimitedList, Default: a, AllowedValues: [a, b c, '', 1]}
  Sizes: {Type: List<Number>, Default: 1, AllowedValues: [1, 2, 3.5]}
"""

FREE = """\
Parameters:
  A: {Type: String, Default: ''}
  B: {Type: String, Default: }
  N: {Type: Number, Default: 0}
  L: {Type: CommaDelimitedList, Default: ''}
  M: {Type: List<Number>, Default: '0'}
  S: {Type: 'AWS::SSM::Parameter::Value<List<String>>', Default: /x}
"""

SUBNETS = 'Subnets = ["subnet-1", "subnet-2"]\n'


def case(kind, template, values, template_name="stack.yaml", values_name="values.toml"):
    files = {name: text for name, text in ((template_name, template), (values_name, values)) if text is not None}
    return {"kind": kind, "args": [template_name, values_name], "stdin": None, "files": files}


def web(kind, values, name="values.toml"):
    return case(kind, WEB, values, values_name=name)


def db(kind, values, name="values.toml"):
    return case(kind, DB, values, "db.json", name)


def picky(kind, values, name="values.toml"):
    return case(kind, PICKY, values, values_name=name)


def free(kind, values, name="values.toml"):
    return case(kind, FREE, values, values_name=name)


# Random templates and values.

SCALARS = ["dev", "a", "", "a,b", "1", "1.5", "true", "01", "x y", "день", 1, 2, 80, -5, 1.5, 2.0, 1e20, True, False]


def toml(value):
    if isinstance(value, list):
        return "[" + ", ".join(map(toml, value)) + "]"
    if isinstance(value, dict):
        return "{" + ", ".join("%s = %s" % (key, toml(item)) for key, item in value.items()) + "}"
    return json.dumps(value, ensure_ascii=False).replace("+", "")


def random_value(rng, null):
    pick = rng.random()
    if pick < 0.6:
        return rng.choice(SCALARS)
    if pick < 0.9:
        return [rng.choice(SCALARS) for _ in range(rng.randint(0, 3))]
    if pick < 0.95 and null:
        return None
    return rng.choice([{"a": 1}, ["a", ["b"]], [{"a": 1}]])


def random_case(rng):
    parameters = {}
    for name in rng.sample(["Stage", "Count", "Zones", "Ports", "Owner", "Debug"], rng.randint(2, 5)):
        kind = rng.choice(["String", "String", "Number", "CommaDelimitedList", "List<Number>", "List<String>"])
        definition = {"Type": kind, "Description": "about " + name}
        if rng.random() < 0.6:
            definition["Default"] = "0"
        if rng.random() < 0.4:
            definition["AllowedValues"] = rng.sample(SCALARS, 9)
        parameters[name] = definition
    form = rng.choice(["toml", "json", "yaml"])
    names = [name for name in parameters if rng.random() < 0.85]
    rng.shuffle(names)
    values = {}
    for name in names:
        definition, value = parameters[name], random_value(rng, form != "toml")
        if "AllowedValues" in definition and rng.random() < 0.6:
            value = rng.choice(definition["AllowedValues"])
            if "List" in definition["Type"]:
                value = [value, rng.choice(definition["AllowedValues"])]
        elif "Number" in definition["Type"] and rng.random() < 0.6:
            value = rng.choice([1, "2", 2.5, -1])
        values[name] = value
    if rng.random() < 0.15:
        values["Extra"] = 1
    template = json.dumps({"Parameters": parameters}, ensure_ascii=False, indent=1)
    if form == "toml":
        text = "".join("%s = %s\n" % (name, toml(value)) for name, value in values.items())
    elif form == "json":
        text = json.dumps(values, ensure_ascii=False)
    else:
        text = "".join("%s: %s\n" % (name, json.dumps(value, ensure_ascii=False)) for name, value in values.items())
    return case("mixed", template, text, rng.choice(["stack.json", "stack.yaml", "stack.template"]), "values." + form)


def cases():
    out = [
        # Everything is a plain string already.
        web("strings", 'Stage = "dev"\nSubnets = "subnet-1"\n'),
        web("strings", 'Subnets = "subnet-1"\nStage = "dev"\n'),
        web("strings", "Stage: prod\nSubnets: subnet-1,subnet-2\nDebug: 'true'\n", "values.yaml"),
        web("strings", '{"Image": "ami \\"x\\" \\\\ ü", "Stage": "test", "Subnets": ""}', "values.json"),
        free("strings", 'A = ""\nB = "two\\nlines"\n'),
        free("strings", "S: /a/b\nA: 'null'\n", "values.yml"),
        free("strings", ""),
        free("strings", "", "values.yaml"),
        free("strings", "# nothing yet\n", "values.yml"),
        free("strings", "{}", "values.json"),
        case("strings", "Resources: {}\n", ""),

        # Numbers, booleans, dates as text.
        web("scalars", 'Stage = "dev"\nCount = 3\nDebug = true\n' + SUBNETS),
        web("scalars", "Debug: false\nStage: dev\nSubnets: 7\nCount: 1.0\n", "values.yaml"),
        web("scalars", '{"Stage": "dev", "Subnets": true, "Count": -0.5, "Image": 1e3}', "values.json"),
        free("scalars", "A = 2026-05-01\nB = 2026-05-01T10:20:30Z\nS = 2026-05-01 10:20:30.5\nL = 07:32:00\n"),
        free("scalars", "A: 2026-05-01\nB: 2026-05-01T10:20:30Z\nS: 2026-05-01 10:20:30\n", "values.yaml"),
        free("scalars", "A: 2026-05-01T10:20:30+02:00\nB: 2026-05-01T10:20:30.250Z\nS: '2026-05-01T10:20:30Z'\n", "values.yaml"),
        free("scalars", "A = 0xff\nB = 1_000\nN = 0b11\nS = 1.50\n"),
        free("scalars", "A = 5e+22\nB = 0.1\nN = 1e-7\nS = 123456789012345678901234567890\n"),
        free("scalars", "A: yes\nB: True\nN: 0o17\nS: 012345678901\n", "values.yaml"),
        free("scalars", "A: 1:30\nB: 1_000\nN: 1e3\nS: .5\n", "values.yaml"),
        db("scalars", "Account: 012345678901\nPort: 5432\n", "values.yaml"),

        # Lists.
        web("lists", 'Stage = "dev"\n' + SUBNETS),
        web("lists", "Stage: dev\nSubnets:\n  - subnet-1\n", "values.yaml"),
        web("lists", 'Stage = ["dev"]\n' + SUBNETS),
        web("lists", '{"Stage": "dev", "Subnets": [["a"], "b"]}', "values.json"),
        web("lists", '{"Stage": "dev", "Subnets": ["a", null]}', "values.json"),
        db("lists", 'Zones = ["a", "b,c", " d "]\nPort = 3306\nWeights = [1, 2.50, "3", -4]\n'),
        db("lists", 'Zones = []\nWeights = []\nPort = 3306\n'),
        free("lists", "L = [true, 1, 1.0, 2026-05-01, \"x\", 07:32:00]\n"),
        free("lists", "L: [yes, True, ~]\nM: [1]\n", "values.yaml"),
        free("lists", "L: [yes, True, 010, 'ü']\nM: 1,2\n", "values.yaml"),
        free("lists", 'S = ["a", "b"]\nL = [{a = 1}]\nM = [[1]]\nA = []\n'),
        free("lists", "S: {a: b}\nL: {}\nN: [1]\n", "values.yaml"),
        free("lists", "[A]\nx = 1\n[[L]]\ny = 2\n"),

        # null keeps the value of the stack.
        web("null", "Stage:\nSubnets: ~\nCount: null\n", "values.yaml"),
        web("null", '{"Subnets": null, "Stage": "prod", "Debug": null}', "values.json"),
        web("null", "Stage: ~\n", "values.yaml"),
        web("null", '{"Stage": null, "Subnets": null, "Bucket": null}', "values.json"),
        db("null", '{"Port": null}', "values.json"),
        db("null", "Port: Null\nZones: 'null'\nWeights: null\nWindow: 'null'\n", "values.yaml"),
        picky("null", "Flag: ~\nRelease: ''\nSize: null\n", "values.yaml"),
        picky("null", '{"Modes": null, "Sizes": [null], "Flag": null}', "values.json"),

        # Names on one side only.
        web("names", ""),
        web("names", 'Stage = "dev"\n'),
        web("names", 'Bucket = "b"\nStage = "dev"\nstage = "dev"\n' + SUBNETS),
        web("names", "Zeta: 1\nAlpha: [1, [2]]\nCount: 1\n", "values.yaml"),
        web("names", 'Stage = "qa"\nBucket = "b"\nCount = "many"\n'),
        db("names", "{}", "values.json"),
        case("names", "Resources: {A: {Type: x}}\n", 'Stage = "dev"\nCount = 1\n'),
        case("names", "Parameters: {}\n", "Größe: 1\n", values_name="values.yaml"),
        case("names", "Parameters: {A: {Type: String}, B: {Type: Number, Default: }, C: {Type: String}}\n", "D: 1\nC: x\n", values_name="values.yml"),
        case("names", "Parameters: {A: {Type: String}, B: {Type: Number, Default: }, C: {Type: String}}\n", "C: x\nA: y\n", values_name="values.yml"),

        # Numbers in JSON syntax.
        web("numbers", 'Count = "03"\nStage = "dev"\n' + SUBNETS),
        web("numbers", 'Count = true\nStage = "dev"\n' + SUBNETS),
        web("numbers", 'Count = " 3"\nStage = "dev"\n' + SUBNETS),
        web("numbers", 'Count = ""\nStage = "dev"\n' + SUBNETS),
        web("numbers", 'Count = [3]\nStage = "dev"\n' + SUBNETS),
        free("numbers", 'N = "-0.5E+3"\nM = "1,2,3"\n'),
        free("numbers", 'N = "1_000"\nM = "1, 2"\n'),
        free("numbers", 'N = "+5"\nM = ""\n'),
        free("numbers", "N: 0x10\nM: [1, 0o10, '0x10']\n", "values.yaml"),
        free("numbers", 'N = ".5"\nM = [1, ""]\n'),
        free("numbers", 'N = nan\nM = [1.0, -0.0, 1e100]\n'),
        free("numbers", "N: 2026-05-01\nM: 2026\n", "values.yaml"),
        free("numbers", 'N = "٣"\nM = "1,"\n'),
        db("numbers", 'Port = "3306"\nWeights = ["1", "x"]\nZones = "1,x"\n'),

        # AllowedValues are compared as texts.
        web("allowed", 'Stage = "Dev"\nDebug = false\n' + SUBNETS),
        web("allowed", 'Stage = "dev,test"\nDebug = "False"\n' + SUBNETS),
        db("allowed", "Port = 3306.0\n"),
        db("allowed", 'Port = "5432"\nZones = [5432]\n'),
        picky("allowed", "Flag: yes\nRelease: 1.10\n", "values.yaml"),
        picky("allowed", "Flag: true\nRelease: '1.10'\n", "values.yaml"),
        picky("allowed", 'Flag = "false"\nRelease = "8"\nSize = 2\n'),
        picky("allowed", 'Release = "010"\nSize = 16\n'),
        picky("allowed", 'Release = 2026-05-01\nSize = "2.0"\nSizes = [1, 3.5, 2]\n'),
        picky("allowed", 'Release = "2026-05-01T00:00:00"\nSize = 1000\nSizes = 3.50\n'),
        picky("allowed", 'Modes = ["a", "b c", 1, ""]\nSizes = "1,2.0"\n'),
        picky("allowed", 'Modes = "a, b c"\nSizes = []\n'),
        picky("allowed", 'Modes = ""\nSizes = [[1]]\nSize = "1e3"\n'),
        picky("allowed", 'Modes = "a,,1"\nSizes = [4, "x"]\nFlag = ""\n'),

        # How the two programs choose a format.
        case("formats", WEB, 'Stage = "dev"\nCount = 1\n' + SUBNETS, "stack.template"),
        case("formats", DB, "Port = 3306\nZones = [1]\n", "db.template"),
        case("formats", DB, "Port = 3306\nWindow = 1\n", "db.yml"),
        case("formats", "Parameters:\n  A: {Type: String, AllowedValues: [on, off, 1:30]}\n", "A: 90\n", "s.yml", "v.yml"),
        case("formats", "Parameters:\n  A: {Type: String, AllowedValues: [on, off, 1:30]}\n", "A: on\n", "s.cfn", "v.yaml"),
        case("formats", "Parameters:\n  Ä: {Type: String, Default: ü}\n", '{"Ä": "ß\\u00e9\\t"}', "s.yaml", "v.json"),
        case("formats", "x: &d {Type: Number}\nParameters: {A: *d, B: *d}\n", "B: &v 1\nA: *v\n", "s.yaml", "v.yaml"),

        # Exit code 2.
        case("unreadable", None, 'Stage = "dev"\n'),
        case("unreadable", WEB, None),
        case("unreadable", WEB, 'Stage = "dev"\n' + SUBNETS, "stack.json"),
        case("unreadable", "Parameters: {A: {Type: String}\n", 'A = "x"\n'),
        case("unreadable", "- Parameters\n", "A = 1\n"),
        case("unreadable", "", ""),
        web("unreadable", 'Stage = "dev"\n' + SUBNETS, "values.txt"),
        web("unreadable", "Stage = dev\n"),
        web("unreadable", '["Stage", "dev"]', "values.json"),
        web("unreadable", "", "values.json"),
        web("unreadable", "Stage: dev\nStage: test\nSubnets: a\n", "values.yaml"),
        web("unreadable", "- Stage: dev\n", "values.yaml"),
    ]
    rng = random.Random(20261225)
    out += [random_case(rng) for _ in range(30)]
    texts = [json.dumps([c["args"], c["files"]]) for c in out]
    assert len(set(texts)) == len(out), "repeated case"
    assert all(sum(len(text.encode()) for text in c["files"].values()) <= 4096 for c in out), "input too long"
    return out
