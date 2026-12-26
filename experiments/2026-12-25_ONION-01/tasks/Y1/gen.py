"""Cases for cfn-uses."""
import json
import random

SITE = """\
AWSTemplateFormatVersion: '2010-09-09'
Parameters:
  Stage:
    Type: String
Resources:
  Bucket:
    Type: AWS::S3::Bucket
    Properties:
      BucketName: !Sub '${AWS::StackName}-${Stage}-data'
  BucketPolicy:
    Type: AWS::S3::BucketPolicy
    DependsOn: Bucket
    Properties:
      Bucket: !Ref Bucket
      PolicyDocument:
        Statement:
          - Effect: Allow
            Action: s3:GetObject
            Resource: !Sub '${Bucket.Arn}/*'
          - Effect: Deny
            Action: s3:DeleteObject
            Resource:
              - !GetAtt Bucket.Arn
              - !Sub '${Bucket.Arn}/private/*'
Outputs:
  BucketUrl:
    Description: Where the Bucket is served
    Value: !GetAtt Bucket.WebsiteURL
  BucketName:
    Value: !Ref Bucket
    Export:
      Name: !Sub '${AWS::StackName}-Bucket'
"""

QUEUES = """\
{
  "Parameters": {"Retries": {"Type": "Number", "Default": 5}},
  "Resources": {
    "Queue": {
      "Type": "AWS::SQS::Queue",
      "Properties": {
        "RedrivePolicy": {
          "deadLetterTargetArn": {"Fn::GetAtt": ["DeadLetters", "Arn"]},
          "maxReceiveCount": {"Ref": "Retries"}
        }
      }
    },
    "DeadLetters": {"Type": "AWS::SQS::Queue"},
    "Alarm": {
      "Type": "AWS::CloudWatch::Alarm",
      "DependsOn": ["Queue", "DeadLetters"],
      "Properties": {
        "Dimensions": [
          {"Name": "QueueName", "Value": {"Fn::GetAtt": "DeadLetters.QueueName"}},
          {"Name": "Queue", "Value": {"Fn::GetAtt": "Queue.QueueName"}}
        ],
        "AlarmActions": [
          {"Ref": "Topic"},
          {"Fn::Sub": "arn:aws:sns:${AWS::Region}:${AWS::AccountId}:${Topic}"}
        ]
      }
    }
  }
}
"""

HOST = """\
Parameters:
  Table:
    Type: String
Resources:
  Web:
    Type: AWS::EC2::Instance
    Metadata:
      AWS::CloudFormation::Init:
        config:
          files:
            /etc/app.conf:
              content: !Sub |
                table=${Table}
                region=${AWS::Region}
              mode: '000644'
            /etc/cfn/cfn-hup.conf:
              content: !Sub |
                [main]
                stack=${AWS::StackId}
                region=${AWS::Region}
            c:\\cfn\\hooks.d\\reload.conf:
              content: !Ref Table
            .profile:
              content: !Sub 'export TABLE=${Table}'
    Properties:
      UserData: !Base64
        Fn::Sub: |
          #!/bin/bash
          start --table ${Table} --id ${!Table}
"""

CDN = """\
Parameters:
  Zone:
    Type: String
Resources:
  Site:
    Type: AWS::S3::Bucket
  Cdn:
    Type: AWS::CloudFront::Distribution
    Properties:
      Comment: !Sub
        - cdn for ${Site} in ${Zone}
        - Site: !GetAtt Site.DomainName
      Aliases:
        - !Sub
          - www.${Zone}
          - Zone: !Ref Zone
        - !Sub www.${Zone}
        - !Sub ['${Site.Arn}/${Path}', {Path: index.html}]
        - !Sub ['${Site.Arn}/${Path}', {Path: !Ref Site, Site: none}]
"""

DEPS = """\
Resources:
  Db:
    Type: AWS::RDS::DBInstance
    Metadata:
      DependsOn: Network
      Resources:
        Old:
          DependsOn: Network
    Properties:
      DependsOn: Network
  Network:
    Type: AWS::EC2::VPC
  Migrate:
    Type: Custom::Migration
    DependsOn:
      - Db
      - Network
      - Db
    Properties:
      Order: [Db, Network]
      Host: !GetAtt Db.Endpoint.Address
  App:
    Type: AWS::ECS::Service
    DependsOn: [Migrate]
  Cache:
    Type: AWS::ElastiCache::CacheCluster
    Properties:
      Vpc: !Ref Network
    DependsOn: Network
"""

NEST = """\
Conditions:
  UseKey: !Not [!Equals [!Ref KeyArn, '']]
Resources:
  Cluster:
    Type: AWS::EKS::Cluster
    Properties:
      Key: !If [UseKey, !Ref KeyArn, !Ref AWS::NoValue]
      Host: !Select [1, !Split ['//', !GetAtt Control.Endpoint]]
      Names: !Join
        - ','
        - - !Ref KeyArn
          - !Sub
            - '${Prefix}-${KeyArn}'
            - Prefix: !If [UseKey, !GetAtt Control.Name, !Ref KeyArn]
"""

SHARED = """\
Metadata:
  net: &net
    Vpc: !Ref Vpc
    Subnets: !Split [',', !Ref Subnets]
Resources:
  Api:
    Type: AWS::ECS::Service
    Properties:
      Network: *net
  Worker:
    Type: AWS::ECS::Service
    Properties:
      Network: *net
      Weights: {80: !Ref Vpc, true: !Ref Subnets, 1.5: [!Ref Vpc]}
"""

TAGS = """\
Resources:
  Vm:
    Type: AWS::EC2::Instance
    Properties:
      Labels:
        app.kubernetes.io/name: !Ref App
        größe.gb: !Ref Size
        a\\b: !Sub '${App}-день'
        '': !Ref App
        'a.b\\c.d': [!Ref Size, {'x.y': !Ref App}]
      Ref: App
"""


def case(kind, template, *args):
    return {"kind": kind, "args": list(args), "stdin": template, "files": {}}


def nested(value, *keys):
    """{keys[0]: {keys[1]: ... value}} as JSON text."""
    for key in reversed(keys):
        value = {key: value}
    return json.dumps(value, ensure_ascii=False)


# Random templates: a long-form structure, written as JSON or as YAML with short functions.

def block(value, pad):
    """What follows `key:` or `-` in block YAML."""
    if isinstance(value, dict) and len(value) == 1:
        (name, arg), = value.items()
        inner = isinstance(arg, dict) and len(arg) == 1 and next(iter(arg)).startswith(("Fn::", "Ref"))
        if (name == "Ref" or name.startswith("Fn::")) and not inner:
            if name == "Fn::GetAtt":
                arg = ".".join(arg)
            return " !" + name.replace("Fn::", "") + block(arg, pad)
    if isinstance(value, dict) and value:
        return "\n" + "".join(pad + scalar(k) + ":" + block(v, pad + "  ") for k, v in value.items())
    if isinstance(value, list) and value:
        return "\n" + "".join(pad + "-" + block(v, pad + "  ") for v in value)
    return " " + scalar(value) + "\n"


def scalar(value):
    if isinstance(value, str) and value.replace(":", "").isalnum() and value.isascii() and value[0].isalpha():
        return value
    return json.dumps(value, ensure_ascii=False)


def random_value(rng, names, depth):
    name, other = rng.choice(names), rng.choice(names)
    pick = rng.randrange(10 if depth else 6)
    if pick == 0:
        return {"Ref": name}
    if pick == 1:
        return {"Fn::GetAtt": [name, rng.choice(["Arn", "Endpoint.Address", "Name"])]}
    if pick == 2:
        return {"Fn::Sub": rng.choice(["${%s}-blue", "x ${%s.Arn}/*", "${!%s} is literal", "$%s and {%s}"]).replace("%s", name)}
    if pick == 3:
        return rng.choice([name, name + "s", "about " + name, "${" + name + "}", 80, True])
    if pick in (4, 5):
        return {"Fn::Sub": ["${%s}/${Path} on ${%s.Name}" % (name, other),
                            {rng.choice(["Path", name, other]): random_value(rng, names, 0)}]}
    if pick == 6:
        return {"Fn::Join": ["-", [random_value(rng, names, depth - 1) for _ in range(rng.randint(1, 3))]]}
    if pick == 7:
        return {"Fn::If": ["Prod", random_value(rng, names, depth - 1), {"Ref": "AWS::NoValue"}]}
    if pick == 8:
        return {rng.choice(["v1.2", "a\\b", "x.y.z", "Key"]): random_value(rng, names, depth - 1),
                "Note": random_value(rng, names, 0)}
    return [random_value(rng, names, depth - 1) for _ in range(rng.randint(1, 3))]


def random_case(rng):
    names = rng.choice([["Db", "DbSecret", "App"], ["Api", "ApiRole", "Logs"], ["Vpc", "VpcLink", "Cache", "Cach"]])
    resources = {}
    for name in names:
        body = {"Type": "AWS::X::" + name}
        if rng.random() < 0.5:
            body["DependsOn"] = rng.choice([rng.choice(names), rng.sample(names, 2)])
        body["Properties"] = {key: random_value(rng, names, 2)
                              for key in rng.sample(["Name", "Role", "Tags", "Env", "Rules"], rng.randint(1, 3))}
        resources[name] = body
    data = {"Resources": resources, "Outputs": {"Main": {"Value": random_value(rng, names, 1)}}}
    text = json.dumps(data, indent=1) if rng.random() < 0.3 else block(data, "").lstrip("\n")
    args = [rng.choice(names[:2])]
    if rng.random() < 0.4:
        where = rng.choice(names)
        args.append(rng.choice(["Resources", "Outputs", "Resources." + where, "Resources.%s.Properties" % where]))
    return case("mixed", text, *args)


def cases():
    init = "Resources.Web.Metadata.AWS::CloudFormation::Init.config.files"
    out = [
        # Rules 1 and 2: Ref, GetAtt as a list, as a string, with a short tag.
        case("ref-getatt", QUEUES, "Retries"),
        case("ref-getatt", QUEUES, "Queue", "Resources.Alarm.Properties"),
        case("ref-getatt", QUEUES, "DeadLetters", "Resources.Queue"),
        case("ref-getatt", "Outputs:\n  A: {Value: !Ref Vpc}\n", "Vpc"),
        case("ref-getatt", "Outputs:\n  A: {Value: !Ref Vpc, Description: Vpc}\n  B: {Value: !Ref VpcId}\n", "VpcId"),
        case("ref-getatt", "Outputs:\n  A:\n    Value: !GetAtt Stack.Outputs.Vpc\n  B:\n    Value: !GetAtt [Stack, Arn]\n"
             "  C:\n    Value:\n      Fn::GetAtt: Stack.Name\n  D:\n    Value: {'Fn::GetAtt': [Vpc, Stack]}\n", "Stack"),
        case("ref-getatt", "Outputs:\n  A:\n    Value: !GetAtt Stack.Outputs.Vpc\n  B:\n    Value: !Ref Vpc\n", "Vpc"),
        case("ref-getatt", nested([{"Ref": "Vpc", "Note": "two entries"}, {"Ref": ["Vpc"]}, {"Ref": "vpc"}, {"ref": "Vpc"},
                                   {"Ref": "Vpc"}], "Metadata", "x"), "Vpc"),
        case("ref-getatt", nested([{"Fn::GetAtt": "VpcLink.Arn"}, {"Fn::GetAtt": "Vpc.Arn"}, {"Fn::GetAtt": ["Vpc", "Arn"], "Note": 1}],
                                  "Outputs", "A", "Value"), "Vpc"),
        case("ref-getatt", "Outputs:\n  A:\n    Value: !Ref AWS::Region\n  B:\n    Value: !Ref AWS::Partition\n", "AWS::Region"),

        # Rule 3: text of Fn::Sub.
        case("sub", SITE, "Stage"),
        case("sub", SITE, "AWS::StackName"),
        case("sub", QUEUES, "Topic"),
        case("sub", QUEUES, "AWS::AccountId"),
        case("sub", "Outputs:\n  A: {Value: !Sub '${Vpc}${VpcId}'}\n  B: {Value: !Sub '${VpcId}'}\n  C: {Value: !Sub '${!Vpc}'}\n", "Vpc"),
        case("sub", "Outputs:\n  A: {Value: '${Vpc}'}\n  B: {Value: !Sub '$Vpc {Vpc} ${ Vpc }'}\n  C: {Value: !Sub '${Vpc.CidrBlock}'}\n", "Vpc"),
        case("sub", "Outputs:\n  A:\n    Value: !Sub |\n      first ${Vpc}\n\n      second: \"${Vpc.Id}\" \\ é\n", "Vpc"),
        case("sub", nested({"Fn::Sub": ["${Vpc} only text"]}, "Outputs", "A", "Value"), "Vpc"),
        case("sub", "Outputs:\n  A:\n    Value: !Sub 0${Vpc}\n  B:\n    Value: !Sub 'день ${Vpc} — ок'\n", "Vpc"),
        case("sub", nested([{"Fn::Sub": "${Vpc}", "Fn::Join": ["", []]}, {"Fn::Sub": "it's ${Vpc}"}], "Outputs", "A"), "Vpc"),

        # Exception of rule 3: a local variable hides the name.
        case("sub-local", CDN, "Site"),
        case("sub-local", CDN, "Zone"),
        case("sub-local", CDN, "Path"),
        case("sub-local", CDN, "Site", "Resources.Cdn.Properties.Aliases"),
        case("sub-local", CDN, "Zone", "Resources.Cdn.Properties.Aliases.0"),
        case("sub-local", CDN, "Site", "Resources.Cdn.Properties.Aliases.-1"),
        case("sub-local", "Outputs:\n  A:\n    Value: !Sub ['${Vpc}', {Vpc: vpc-1}]\n  B:\n    Value: !Sub ['${Vpc}', {vpc: !Ref Vpc}]\n", "Vpc"),
        case("sub-local", "Outputs:\n  A:\n    Value: !Sub\n      - ${Vpc.Arn}\n      - {Vpc: !Sub '${Vpc}', Date: 2026-05-01, N: 3}\n", "Vpc"),
        case("sub-local", "Outputs:\n  A:\n    Value: !Sub\n      - ${Vpc.Arn} ${Date}\n      - {Date: 2026-05-01, N: 3, On: yes, Zip: '0123'}\n", "Vpc"),
        case("sub-local", "Outputs:\n  A:\n    Value: !Sub\n      - ${Outer}\n      - Outer: !Sub\n          - ${Vpc}/${Inner}\n          - Inner: !Ref Vpc\n", "Vpc"),

        # Rule 4: DependsOn of a resource and look-alikes elsewhere.
        case("dependson", DEPS, "Network"),
        case("dependson", DEPS, "Db"),
        case("dependson", DEPS, "Migrate"),
        case("dependson", DEPS, "Network", "Resources.Migrate"),
        case("dependson", DEPS, "Network", "Resources.Cache.DependsOn"),
        case("dependson", DEPS, "Db", "Resources.Migrate.DependsOn.0"),
        case("dependson", QUEUES, "Queue"),
        case("dependson", QUEUES, "DeadLetters"),
        case("dependson", nested({"A": {"DependsOn": "Vpc"}, "B": {"DependsOn": ["VpcLink"]}, "C": {"DependsOn": ["VpcLink", "Vpc"]}}, "Resources"), "Vpc"),
        case("dependson", "Outputs:\n  A:\n    DependsOn: Vpc\nResources:\n  DependsOn:\n    Type: Custom::Vpc\n    Properties: {DependsOn: [Vpc]}\n"
             "  B:\n    DependsOn: [Vpc]\n", "Vpc"),

        # Functions inside functions.
        case("nested", NEST, "KeyArn"),
        case("nested", NEST, "Control"),
        case("nested", NEST, "AWS::NoValue"),
        case("nested", NEST, "KeyArn", "Resources.Cluster.Properties.Names"),
        case("nested", NEST, "KeyArn", "Resources.Cluster.Properties.Names.Fn::Join.1.-1"),
        case("nested", NEST, "KeyArn", "Conditions.UseKey"),
        case("nested", SHARED, "Vpc"),
        case("nested", SHARED, "Subnets"),
        case("nested", HOST, "Table", "Resources.Web.Properties"),
        case("nested", nested({"Fn::Sub": ["${A}", {"A": {"Fn::Sub": ["${B}", {"B": {"Fn::Sub": "${Vpc}"}}]}}]}, "Outputs", "X", "Value"), "Vpc"),

        # Keys that need escaping, empty and non-ASCII keys, keys that were not strings.
        case("escaped-key", HOST, "Table"),
        case("escaped-key", HOST, "AWS::Region"),
        case("escaped-key", HOST, "AWS::StackId"),
        case("escaped-key", HOST, "Table", init + ".c:\\\\cfn\\\\hooks\\.d\\\\reload\\.conf"),
        case("escaped-key", HOST, "AWS::Region", init + "./etc/app\\.conf"),
        case("escaped-key", HOST, "Table", init + ".\\.profile.content"),
        case("escaped-key", TAGS, "App"),
        case("escaped-key", TAGS, "Size"),
        case("escaped-key", TAGS, "App", "Resources.Vm.Properties.Labels.a\\.b\\\\c\\.d.-1.x\\.y"),
        case("escaped-key", TAGS, "App", "Resources.Vm.Properties.Labels."),
        case("escaped-key", SHARED, "Vpc", "Resources.Worker.Properties.Weights"),
        case("escaped-key", SHARED, "Subnets", "Resources.Worker.Properties.Weights.true"),

        # KEY limits the search, the printed keys stay complete.
        case("subtree", SITE, "Bucket"),
        case("subtree", SITE, "Bucket", "Outputs"),
        case("subtree", SITE, "Bucket", "Resources.BucketPolicy"),
        case("subtree", SITE, "Bucket", "Resources.BucketPolicy.Properties.PolicyDocument.Statement"),
        case("subtree", SITE, "Bucket", "Resources.BucketPolicy.Properties.PolicyDocument.Statement.-1"),
        case("subtree", SITE, "Bucket", "Resources.BucketPolicy.Properties.PolicyDocument.Statement.-1.Resource.-2"),
        case("subtree", SITE, "Bucket", "Resources.BucketPolicy.Properties.PolicyDocument.Statement.0.Resource"),
        case("subtree", SITE, "Bucket", "Outputs.BucketName.Value"),
        case("subtree", SITE, "Bucket", "Outputs.BucketName.Value.Ref"),
        case("subtree", SITE, "AWS::StackName", "Outputs"),
        case("subtree", QUEUES, "DeadLetters", "Resources.Alarm.Properties.Dimensions.-2.Value"),
        case("subtree", nested([[{"Ref": "Vpc"}, 1], [2, {"Ref": "Vpc"}, {"Ref": "Vpc"}]], "Metadata", "m"), "Vpc", "Metadata.m.-1"),
        case("subtree", nested([[{"Ref": "Vpc"}, 1], [2, {"Ref": "Vpc"}, {"Ref": "Vpc"}]], "Metadata", "m"), "Vpc", "Metadata.m.0.-2"),

        # Nothing found: exit code 1.
        case("none", SITE, "BucketPolicy"),
        case("none", SITE, "Url"),
        case("none", SITE, "bucket"),
        case("none", SITE, "Stage", "Outputs"),
        case("none", CDN, "Cdn"),
        case("none", DEPS, "App"),
        case("none", HOST, "Web"),
        case("none", "{}", "Bucket"),
        case("none", "Resources:\n  A:\n    Type: Vpc\n    Properties: {Vpc: '${Vpc}', Name: Vpc, Get: [Vpc, Arn]}\n", "Vpc"),

        # Exit code 2.
        case("bad", None, "Bucket"),
        case("bad", "- Ref: Bucket\n", "Bucket"),
        case("bad", "Resources:\n  A: {Value: !Ref Bucket\n", "Bucket"),
        case("bad", "x: &x {Value: !Ref Bucket}\ny:\n  <<: *x\n", "Bucket"),
        case("bad", SITE, "Bucket", "Resources.Buckets"),
        case("bad", SITE, "Bucket", "Resources.BucketPolicy.Properties.PolicyDocument.Statement.2"),
        case("bad", SITE, "Bucket", "Resources.BucketPolicy.Properties.PolicyDocument.Statement.Effect"),
        case("bad", SITE, "Bucket", "Resources.BucketPolicy.DependsOn.Bucket"),
        case("bad", TAGS, "App", "Resources.Vm.Properties.Labels.app.kubernetes.io/name"),
    ]
    rng = random.Random(20261225)
    out += [random_case(rng) for _ in range(26)]
    texts = [json.dumps([c["args"], c["stdin"]]) for c in out]
    assert len(set(texts)) == len(out), "repeated case"
    assert all(len((c["stdin"] or "").encode()) <= 4096 for c in out), "input too long"
    return out
