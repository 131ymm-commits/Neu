"""ONION-01, пилот: свои строки без файлов, скопированных из установленных библиотек. Мера названа после пробы, до основной части (план, §13): в пробе модель, писавшая jtbl с нуля, скопировала tabulate - 2676 строк из 2969.
Файл чужой, если не меньше половины его строк от 12 знаков (и их не меньше 20) дословно стоят в текстах библиотек образа. Денег не стоит.
Запуск: python3 own.py ВЫХОД.json ПАПКА [ПАПКА ...]"""
import glob, json, lzma, subprocess, sys

import box as B

CODE = "import json,os,site\nS=site.getsitepackages()[0];o={}\nfor r,d,fs in os.walk(S):\n  for f in fs:\n    if f.endswith('.py'):\n      p=os.path.join(r,f)\n      try: o[os.path.relpath(p,S)]=open(p,encoding='utf-8').read()\n      except UnicodeDecodeError: pass\nprint(json.dumps(o))"


def long(s): return [x.strip() for x in s.split('\n') if len(x.strip()) >= 12]


def known(texts): return {x for s in texts.values() for x in long(s)}


def library(image='libs'): return json.loads(subprocess.run(['docker', 'run', '--rm', '--network', 'none', f'onion01:{image}', 'python3', '-c', CODE], capture_output=True, check=True, env=B.CLEAN).stdout)


def copied(files, lib):
    """Чужие файлы: имя -> непустых строк."""
    out = {}
    for f, s in files.items():
        x = long(s)
        if f.endswith('.py') and len(x) >= 20 and sum(q in lib for q in x) >= .5 * len(x): out[f] = sum(bool(q.strip()) for q in s.split('\n'))
    return out


def main(out, dirs):
    lib = known(library()); res = {}
    for d in dirs:
        for p in sorted(glob.glob(d + '/**/runs/*.json.xz', recursive=True)):
            j = json.loads(lzma.open(p).read()); c = copied(j['код'], lib); r = {'фаза': j['фаза'], 'программа': j.get('программа') or j.get('задание'), 'цена': j['цена'], 'добавлено': j['строки']['добавлено'], 'чужие файлы': c}
            if j['фаза'] == 'scratch': r['своих строк'] = j['строки']['добавлено'] - sum(c.values())      # с нуля: до прогона кода нет, поэтому весь чужой файл - из добавленного
            res[f"{j['модель']} {j['id']}"] = r
            if c or j['фаза'] == 'scratch': print(j['id'], json.dumps({k: r[k] for k in ('добавлено', 'своих строк', 'чужие файлы') if k in r}, ensure_ascii=False), flush=True)
    json.dump(res, open(out, 'w'), ensure_ascii=False, indent=1); print('прогонов', len(res), 'с чужими файлами', sum(bool(r['чужие файлы']) for r in res.values()), 'строк в библиотеках', len(lib))


if __name__ == '__main__': main(sys.argv[1], sys.argv[2:])
