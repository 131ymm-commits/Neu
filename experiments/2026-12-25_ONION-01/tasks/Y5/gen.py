"""Cases for cfn-rules."""
import json
import random

RULES = """\
AWS::S3::Bucket:
  BucketName: str(matches='^[a-z0-9.-]+$', max=20, required=False)
  Encryption: include('encryption')
  Tags: list(include('tag'), min=1)
  AccessControl: enum('Private', required=False)
AWS::SQS::Queue:
  QueueName: str(required=False)
  Delay: int(min=0, max=900, required=False)
  Redrive: map(required=False)
  Tags: list(include('tag'), max=2, required=False)
AWS::IAM::Role:
  Policy:
    Version: enum('2012-10-17')
    Statement: list(include('statement'))
  Managed: list(str(starts_with='arn:aws:iam::aws:'), max=2, required=False)
  Labels: map(str(), int(), key=str(min=2), required=False)
---
encryption:
  Rules: list(any(), min=1, max=1)
  KeyId: str(required=False)
tag:
  Key: str(min=1)
  Value: str()
statement:
  Effect: enum('Allow', 'Deny')
  Action: any(str(exclude='*'), list(str(exclude='*')))
  Resource: any()
"""

LOOSE = """\
AWS::S3::Bucket: include('any-bucket', strict=False)
AWS::Lambda::Function: map(any(str(), int(), map()), min=2)
Custom::Thing:
  size: include('sizes')
  names: list(str(), min=2, required=False)
  when: day(required=False)
---
any-bucket:
  Encryption: any()
sizes: enum('S', 'M')
"""

BUCKET = """\
Resources:
  Data:
    Type: AWS::S3::Bucket
    Properties:
      BucketName: !Sub '${AWS::StackName}-data'
      Encryption:
        Rules:
          - Default: {SSEAlgorithm: AES256}
      Tags:
        - {Key: team, Value: !Ref Team}
"""

STACK = """\
Parameters:
  Team: {Type: String}
Conditions:
  Prod: !Equals [!Ref 'AWS::Region', eu-west-1]
Resources:
  Data:
    Type: AWS::S3::Bucket
    Properties:
      BucketName: Company_Data
      Encryption: {Rules: []}
  Jobs:
    Type: AWS::SQS::Queue
    DependsOn: Data
    Properties:
      Delay: '30'
      Redrive: {deadLetterTargetArn: !GetAtt Dead.Arn, maxReceiveCount: 5}
  Topic:
    Type: AWS::SNS::Topic
    Properties: {Anything: 1}
  Dead:
    Type: AWS::SQS::Queue
  Runner:
    Type: AWS::IAM::Role
    Properties:
      Policy:
        Version: 2012-10-17
        Statement:
          - {Effect: Allow, Action: 's3:*', Resource: !GetAtt Data.Arn}
      Managed: ['arn:aws:iam::aws:policy/ReadOnly', 'arn:aws:iam::123456789012:policy/x']
Outputs:
  Queue: {Value: !Ref Jobs}
"""


def case(kind, rules, template, name="stack.yaml"):
    files = {} if rules is None else {"rules.yaml": rules}
    if template is not None:
        files[name] = template
    return {"kind": kind, "args": ["rules.yaml", name], "stdin": None, "files": files}


def resources(*items):
    """A template from (name, type, YAML of the properties) with each property on its own line."""
    text = "Resources:\n"
    for name, resource_type, properties in items:
        text += "  %s:\n    Type: %s\n" % (name, resource_type)
        if properties:
            text += "    Properties:\n" + "".join("      " + line + "\n" for line in properties.rstrip("\n").split("\n"))
    return text


def bucket(kind, properties):
    return case(kind, RULES, resources(("Data", "AWS::S3::Bucket", properties)))


def queue(kind, properties):
    return case(kind, RULES, resources(("Jobs", "AWS::SQS::Queue", properties)))


def role(kind, properties):
    return case(kind, RULES, resources(("Runner", "AWS::IAM::Role", properties)))


def thing(kind, properties, resource_type="Custom::Thing"):
    return case(kind, LOOSE, resources(("Thing", resource_type, properties)))


GOOD = "Encryption: {Rules: [1]}\nTags: [{Key: a, Value: b}]\n"
POLICY = "Policy: {Version: 2012-10-17, Statement: [{Effect: Allow, Action: 's3:Get', Resource: x}]}\n"


# Random templates in long form.

def random_scalar(rng, good, bad):
    pick = rng.random()
    if pick < 0.45:
        return good
    if pick < 0.7:
        return rng.choice(bad)
    if pick < 0.82:
        return rng.choice([{"Ref": "Name"}, {"Fn::Sub": "${Name}-x"}, {"Fn::GetAtt": ["Other", "Arn"]},
                           {"Fn::Join": ["-", [{"Fn::If": ["Prod", "a", "b"]}, bad[0]]]}])
    if pick < 0.95:
        return {"Fn::If": ["Prod", random_scalar(rng, good, bad), random_scalar(rng, good, bad)]}
    return {"Ref": "AWS::NoValue"}


def random_tags(rng):
    tags = []
    for _ in range(rng.randint(1, 3)):
        tag = {"Key": random_scalar(rng, "team", ["", 5]), "Value": random_scalar(rng, "x", [7, None, ["x"]])}
        if rng.random() < 0.15:
            tag["Note"] = 1
        if rng.random() < 0.3:
            tag = {"Fn::If": ["Big", tag, rng.choice([{"Ref": "AWS::NoValue"}, {"Key": "k"}, tag])]}
        tags.append(tag)
    return tags


def random_resource(rng):
    kind = rng.choice(["AWS::S3::Bucket"] * 4 + ["AWS::SQS::Queue"] * 5 + ["AWS::SNS::Topic"])
    if kind == "AWS::S3::Bucket":
        properties = {
            "BucketName": random_scalar(rng, "data", ["Data", "a" * 25, 5]),
            "Encryption": rng.choice([{"Rules": ["x"]}, {"Rules": []}, {"Rules": [{"Ref": "R"}, 1]}, {"Ref": "E"}, {}]),
            "Tags": random_tags(rng),
            "AccessControl": random_scalar(rng, "Private", ["PublicRead"]),
        }
    else:
        properties = {
            "QueueName": random_scalar(rng, "jobs", [1, ["jobs"]]),
            "Delay": random_scalar(rng, 30, [901, -1, "30", 1.5, True]),
            "Redrive": random_scalar(rng, {"n": 1}, ["x", []]),
            "Tags": random_scalar(rng, random_tags(rng), [{}, "team"]),
        }
    for key in list(properties):
        if rng.random() < 0.3:
            del properties[key]
    if rng.random() < 0.2:
        properties[rng.choice(["Extra", "tags", "Größe"])] = random_scalar(rng, 1, [2])
    return {"Type": kind, "Properties": properties} if rng.random() < 0.95 else {"Type": kind}


def random_case(rng):
    names = rng.sample(["Zeta", "Alpha", "Main", "Jobs", "B2"], rng.randint(1, 3))
    template = {"Resources": {name: random_resource(rng) for name in names}}
    name = rng.choice(["stack.json", "stack.yaml"])
    return case("mixed", RULES, json.dumps(template, indent=1, ensure_ascii=False), name)


def cases():
    out = [
        # Rule 1: which resources are checked, and how.
        case("resources", RULES, STACK),
        case("resources", RULES, BUCKET),
        case("resources", RULES, resources(("B", "AWS::SQS::Queue", "Delay: 1000"), ("A", "AWS::SQS::Queue", "Delay: -1"), ("C", "AWS::SQS::Queue", "Delay: 1"))),
        case("resources", RULES, resources(("Jobs", "AWS::SQS::Queue", ""), ("Data", "AWS::S3::Bucket", ""))),
        case("resources", RULES, "Resources: {}\nOutputs: {}\n"),
        case("resources", RULES, "Description: only text\n"),
        case("resources", RULES, resources(("Topic", "AWS::SNS::Topic", "BucketName: 5"), ("Other", "aws::s3::bucket", ""))),
        case("resources", RULES, resources(("Data", "AWS::S3::Bucket", "") , ("Größe", "AWS::S3::Bucket", GOOD + "Größe: 1"))),
        case("resources", "AWS::S3::Bucket: {}\n", BUCKET),
        case("resources", LOOSE, BUCKET + "  Empty:\n    Type: AWS::S3::Bucket\n"),

        # Wording of errors in values, lists, mappings and includes.
        bucket("wording", GOOD + "BucketName: My_Bucket\nAccessControl: PublicRead\n"),
        bucket("wording", GOOD + "BucketName: a-very-long-name-of-a-bucket\nAccessControl:\n"),
        bucket("wording", "Encryption: {Rules: [], KeyId: 5}\nTags: []\n"),
        bucket("wording", "Encryption: aws:kms\nTags: {Key: a, Value: b}\n"),
        bucket("wording", "Encryption: {Rules: [1, 2]}\nTags: [{Key: '', Value: 1}, team, {Value: x}]\n"),
        queue("wording", "Delay: 12.5\nRedrive: []\nQueueName: 2026-05-01\n"),
        queue("wording", "Tags: [{Key: a, Value: b}, {Key: c, Value: d}, {Key: e, Value: !Ref E}]\n"),
        role("wording", "Policy: {Version: 2008-10-17, Statement: [{Effect: allow, Action: 's3:*', Resource: '*'}]}\n"),
        role("wording", "Policy: {Version: 2012-10-17, Statement: [{Effect: Allow, Action: ['s3:Get', '*'], Resource: ~}]}\nManaged: [x, 1]\n"),
        role("wording", POLICY + "Labels: {ab: 1, c: 2}\n"),
        role("wording", POLICY + "Labels: {ab: 1.5, cd: [x], ef: yes}\n"),
        role("wording", "Policy: {}\nManaged: [a, b, c]\n"),

        # Rule 2: functions satisfy everything.
        bucket("functions", "BucketName: !Ref Name\nEncryption: !Ref E\nTags: !Ref TagList\nAccessControl: !Ref Acl\n"),
        bucket("functions", "Encryption: {Rules: !Ref Rules, KeyId: !GetAtt Key.Arn}\nTags: [!Ref Tag, {Key: !Sub '${A}', Value: !ImportValue x}]\n"),
        bucket("functions", "Encryption: {Rules: [!Ref A, !Ref B]}\nTags: [{Key: !Ref K}]\n"),
        bucket("functions", "BucketName: {Ref: Name, Note: x}\nEncryption: {'Fn::Sub': x, KeyId: k}\nTags: [{Key: {Condition: Prod}, Value: b}]\n"),
        bucket("functions", GOOD + "Extra: !Ref Extra\n"),
        queue("functions", "Delay: !Ref Delay\nQueueName: {'Fn::FindInMap': [Names, !Ref 'AWS::Region', queue]}\nRedrive: !GetAtt Dead.Policy\n"),
        queue("functions", "Delay: {ref: Delay}\nQueueName: {'Fn:Sub': x}\nRedrive: {arn: !GetAtt Dead.Arn}\n"),
        queue("functions", "Tags: ['Fn::Transform': {Name: Tags}, {Key: 1, Value: !Select [0, !Split [',', !Ref V]]}]\n"),
        role("functions", "Policy: !Ref Policy\nManaged: [!Sub 'arn:${AWS::Partition}:x', !ImportValue arn, !Ref C]\n"),
        role("functions", "Policy: {Version: !Ref V, Statement: [{Effect: Allow, Action: [!Sub 's3:*', '*'], Resource: !Sub '${B}/*'}]}\nLabels: !Ref L\n"),
        thing("functions", "Code: !Ref C\n", "AWS::Lambda::Function"),
        thing("functions", "size: !Ref S\nnames: !Split [',', a]\nwhen: !Ref W\n"),

        # Rule 3: both outcomes of Fn::If.
        queue("if", "Delay: !If [Prod, 1000, 5]\n"),
        queue("if", "Delay: !If [Prod, 5, 1000]\nQueueName: !If [Prod, 1, 2]\n"),
        queue("if", "Delay: !If [Prod, 1000, 1000]\n"),
        queue("if", "Delay: !If [Prod, !If [Big, 1, 2000], !If [Big, 3000, -4]]\n"),
        queue("if", "Delay: !If [Prod, !Ref D, !If [Big, 3000, !Ref D]]\nTags: !If [Prod, [{Key: a}], !Ref Tags]\n"),
        bucket("if", "Encryption: !If [Prod, {Rules: [1]}, {Rules: []}]\nTags: [!If [Prod, {Key: a, Value: b}, {Key: a}]]\n"),
        bucket("if", GOOD + "BucketName: !Sub ['${X}', {X: !If [Prod, A_B, C_D]}]\nAccessControl: !If [Prod, Private, PublicRead]\n"),
        bucket("if", "Encryption: {Rules: [!If [Prod, a, b], !Join ['', [!If [Prod, x, y], z]]]}\nTags: !If [Prod, !If [Big, [], [{}]], {}]\n"),
        role("if", POLICY + "Managed: [!If [Prod, 'arn:aws:iam::aws:a', b], !If [Prod, c, d]]\n"),
        role("if", "Policy:\n  Version: !If [Prod, 2012-10-17, 2008-10-17]\n  Statement:\n    'Fn::If':\n      - Prod\n"
                   "      - [{Effect: Allow, Action: '*', Resource: x}]\n      - [{Effect: Deny, Action: x, Resource: !If [Big, 1, 2]}]\n"),
        thing("if", "size: !If [Prod, S, XL]\nnames: !If [Prod, [a], [b]]\n"),
        queue("if", "Delay: {'Fn::If': [Prod, 1000, 5], Note: x}\nRedrive: {'Fn::If': [Prod, x, 5], Note: x}\n"),

        # Rule 4: AWS::NoValue.
        bucket("novalue", "Encryption: !Ref AWS::NoValue\nTags: [{Key: a, Value: b}]\nBucketName: !Ref AWS::NoValue\n"),
        bucket("novalue", "Encryption: !If [Prod, {Rules: [1]}, !Ref AWS::NoValue]\nTags: [!If [Prod, {Key: a, Value: b}, !Ref AWS::NoValue]]\n"),
        bucket("novalue", "Encryption: {Rules: [!Ref AWS::NoValue, 1, !Ref AWS::NoValue]}\nTags: [!Ref AWS::NoValue, {Key: a}, {Value: !Ref AWS::NoValue, Key: 1}]\n"),
        bucket("novalue", GOOD + "Extra: !Ref AWS::NoValue\nOther: !If [Prod, !Ref AWS::NoValue, 1]\n"),
        bucket("novalue", "Encryption: {Rules: !If [Prod, [!Ref AWS::NoValue], [1]]}\nTags: [!If [Prod, !Ref AWS::NoValue, {Key: a, Value: b}], {Key: ''}]\n"),
        queue("novalue", "Delay: !If [Prod, !Ref AWS::NoValue, !If [Big, 1000, !Ref AWS::NoValue]]\n"),
        queue("novalue", "Tags: [{Key: a, Value: b}, !If [Prod, !Ref AWS::NoValue, {Key: c, Value: d}], {Key: e, Value: !Ref V}]\n"),
        queue("novalue", "Redrive: {a: !Ref AWS::NoValue}\nDelay: 'AWS::NoValue'\nQueueName: {Ref: 'AWS::NoValue', Note: x}\n"),
        queue("novalue", "Tags: [a, !Ref AWS::NoValue, {Key: b, Value: !Join ['', [x, !Ref AWS::NoValue, !If [P, y, z]]]}, 5]\n"),
        role("novalue", "Policy: {Version: !If [P, !Ref AWS::NoValue, 2012-10-17], Statement: []}\nManaged: [!Ref AWS::NoValue, x, !Ref A, !Ref B]\n"),
        thing("novalue", "names: [a, !Ref AWS::NoValue]\nwhen: !Ref AWS::NoValue\n"),

        # Properties that the rules do not know.
        bucket("unexpected", GOOD + "accessControl: Private\nZ: 1\n_a: 1\nB: 2\nLogs: {A: 1}\n"),
        bucket("unexpected", "Encryption: {Rules: [1], Algorithm: x, 'a.b': 1}\nTags: [{Key: a, Value: b, Extra: c}, {key: a}]\n"),
        queue("unexpected", "Redrive: {anything: {goes: [here]}}\nFifo: yes\n80: a\n9: b\n"),
        role("unexpected", "Policy: {Version: 2012-10-17, Statement: [{Effect: Allow, Action: a, Resource: b, Sid: c, Principal: d}], Id: x}\n"),
        case("unexpected", LOOSE, resources(("A", "AWS::S3::Bucket", "Encryption: 1\nMore: 2"), ("B", "AWS::S3::Bucket", "More: 2"))),
        thing("unexpected", "a: [1]\nb: 1.5\nc: x\n", "AWS::Lambda::Function"),
        thing("unexpected", "size: 5\nSize: 5\n"),

        # How the template is read.
        case("reading", RULES, json.dumps({"Resources": {"R": {"Type": "AWS::SQS::Queue", "Properties": {
            "Delay": {"Fn::If": ["P", 1e3, {"Ref": "AWS::NoValue"}]}, "QueueName": "2026-05-01"}}}}, indent=2), "stack.json"),
        case("reading", RULES, resources(("Jobs", "AWS::SQS::Queue", "QueueName: 2026-05-01\nDelay: 0x10\n")), "stack.yml"),
        case("reading", RULES, resources(("Jobs", "AWS::SQS::Queue", "QueueName: yes\nDelay: 1:00\nTags: ~\nRedrive: ~\n"))),
        case("reading", RULES, resources(("Jobs", "AWS::SQS::Queue", "QueueName: 'on'\nDelay: 1e2\n")), "stack.template"),
        thing("reading", "size: S\nwhen: 2026-05-01\n"),
        case("reading", RULES, "x: &t [{Key: 5, Value: &r !Ref V}]\nResources:\n  A: {Type: AWS::SQS::Queue, Properties: {Tags: *t}}\n"
                               "  B: {Type: AWS::SQS::Queue, Properties: {QueueName: *r, Delay: *r, Tags: *t}}\n"),
        case("reading", RULES, resources(("Jobs", "AWS::SQS::Queue", "Tags:\n  - Key: \"a\\tb\"\n    Value: [ü, 'q\"', 'it''s']\n"))),

        # Exit code 2.
        case("unreadable", None, BUCKET),
        case("unreadable", "", BUCKET),
        case("unreadable", "AWS::S3::Bucket:\n  A: string()\n", BUCKET),
        case("unreadable", "AWS::S3::Bucket: {A: [str()}\n", BUCKET),
        case("unreadable", RULES, None),
        case("unreadable", RULES, ""),
        case("unreadable", RULES, "- Resources\n"),
        case("unreadable", RULES, "Resources: {A: {Type: x}\n"),
        case("unreadable", RULES, BUCKET, "stack.json"),
        case("unreadable", RULES, "x: &x {Type: AWS::S3::Bucket}\nResources:\n  A: {<<: *x}\n"),
    ]
    rng = random.Random(20261225)
    out += [random_case(rng) for _ in range(30)]
    texts = [json.dumps([c["args"], c["files"]]) for c in out]
    assert len(set(texts)) == len(out), "repeated case"
    assert all(sum(len(text.encode()) for text in c["files"].values()) <= 4096 for c in out), "input too long"
    return out
