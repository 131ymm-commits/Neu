"""ONION-01B: эталон второй ветви. Исходные программы остаются собой, подменены только чтение и запись YAML: одни правила на всех.
Правила (PLAN-BRANCHES.md, список отличий): читает и пишет PyYAML, как уже читают три программы из четырёх; буквы печатаются буквами; текст с переносами - в двойных кавычках.
В образ кладётся только в скомпилированном виде. Переменная ONE_RULES включает правила по одному - для счёта, сколько ответов меняет каждое."""
import os

RULES = {'shyaml': ('letters', 'breaks', 'python'), 'cfn-flip': ('merge', 'lists', 'tabs'), 'remarshal': ('read', 'write'), 'yamale': ('tags',)}
STR = 'tag:yaml.org,2002:str'


def rules(program):
    said = os.environ.get('ONE_RULES'); return set(RULES[program]) if said is None else {r for r in said.split(',') if r} & set(RULES[program])


def reader(yaml, on_tag):
    """Один читатель: значения по YAML 1.1, <<: раскрывается, из повторных ключей остаётся последний, незнакомая метка сохраняется вместе со значением."""
    class Reader(yaml.CSafeLoader): pass

    def keep(loader, node):
        if isinstance(node, yaml.ScalarNode): value = loader.construct_scalar(node)
        elif isinstance(node, yaml.SequenceNode): value = loader.construct_sequence(node, deep=True)
        else: value = loader.construct_mapping(node, deep=True)
        return on_tag(node.tag, value)

    Reader.add_constructor(None, keep); return Reader


def quoted_breaks(dumper, text): return dumper.represent_scalar(STR, text, style='"' if '\n' in text else None)


def shyaml(on):
    import shyaml as S, yaml
    if 'python' in on:                       # писатель PyYAML на Python: этот вид обещает справка shyaml (строка "..." после одиночного значения, кавычки у слова под меткой)
        class Dumper(yaml.SafeDumper): pass
        Dumper.add_representer(S.MyOrderedDict, lambda d, x: d.represent_dict(x.items())); Dumper.add_multi_representer(S.EncapsulatedNode, S.represent_encapsulated_node); S.ShyamlSafeDumper = Dumper
    if 'breaks' in on: S.ShyamlSafeDumper.add_representer(str, quoted_breaks)
    if 'letters' in on:
        def yaml_dump(value): return yaml.dump(value, default_flow_style=False, Dumper=S.ShyamlSafeDumper, allow_unicode=True)
        S.yaml_dump = yaml_dump


def cfn_flip(on):
    import cfn_tools, yaml
    from cfn_tools import yaml_dumper as W, yaml_loader as L
    if 'merge' in on:
        old = L.construct_mapping

        def construct_mapping(self, node, deep=False): self.flatten_mapping(node); return old(self, node, deep=deep)

        L.CfnYamlLoader.add_constructor(L.TAG_MAP, construct_mapping)
    if 'tabs' in on:                         # тот же разборщик, что у остальных: табуляция в JSON, прочитанном как YAML, допустима
        class Loader(yaml.CSafeLoader): pass
        Loader.yaml_constructors = dict(L.CfnYamlLoader.yaml_constructors); Loader.yaml_multi_constructors = dict(L.CfnYamlLoader.yaml_multi_constructors); cfn_tools.CfnYamlLoader = Loader
    if 'lists' in on: del W.CfnYamlDumper.increase_indent


def remarshal(on):
    import yaml
    from remarshal.codecs import yaml as M
    from remarshal.document import TaggedValue
    Reader = reader(yaml, TaggedValue); old = M.YAMLDecoder.decode

    def decode(self, data):
        if self.version == (1, 2): return old(self, data)          # явно названная версия 1.2 читается по-прежнему
        try: return yaml.load(data, Loader=Reader)
        except yaml.YAMLError as e: raise ValueError(f'Cannot parse as YAML ({getattr(e, "problem", None) or e})')

    def encode(self, data, options):
        class Dumper(yaml.SafeDumper): pass

        def text(d, s): return d.represent_scalar(STR, s, style=(options.style_newline or options.style or '"') if '\n' in s else options.style or None)

        def tagged(d, x): node = d.represent_data(x.value); node.tag = x.tag; return node

        Dumper.add_representer(str, text); Dumper.add_representer(TaggedValue, tagged); Dumper.add_representer(set, lambda d, x: d.represent_set(sorted(x, key=str)))      # множество - по порядку названий, как у shyaml: иначе порядок случаен
        if options.expand_aliases: Dumper.ignore_aliases = lambda *_: True
        try: return yaml.dump(data, Dumper=Dumper, default_flow_style=False, default_style=options.style or None, allow_unicode=True, sort_keys=False, indent=options.indent, width=options.width, version=options.version).encode()
        except yaml.YAMLError as e: raise ValueError(f'Cannot convert data to YAML ({getattr(e, "problem", None) or e})')

    if 'read' in on: M.YAMLDecoder.decode = decode
    if 'write' in on: M.YAMLEncoder.encode = encode


def yamale(on):
    import yaml
    from yamale.readers import yaml_reader as R
    if 'tags' in on: Reader = reader(yaml, lambda tag, value: value); R._parsers['pyyaml'] = lambda f: list(yaml.load_all(f, Loader=Reader))


def run(program):
    if os.environ.get('ONE_LOADER') == 'py': import yaml; yaml.CSafeLoader, yaml.CSafeDumper = yaml.SafeLoader, yaml.SafeDumper      # только для проверки, хватает ли слов просьбы: тот же PyYAML без библиотеки на C
    on = rules(program); globals()[program.replace('-', '_')](on)
    if program == 'shyaml':
        import sys; sys.argv[0] = 'shyaml'; from shyaml import entrypoint as main
    elif program == 'cfn-flip': from cfn_flip.main import main
    elif program == 'remarshal': from remarshal.main import main
    else: from yamale.command_line import main
    return main()
