"""Внутри контейнера: вызвать cases() из файла автора и отдать JSON. Второй вызов обязан дать то же самое."""
import base64, importlib.util, json, sys


def enc(x):
    if x is None: return None
    if isinstance(x, dict): return base64.b64encode(base64.b64decode(x['b64'], validate=True)).decode()
    if isinstance(x, bytes): return base64.b64encode(x).decode()
    return base64.b64encode(x.encode('utf-8')).decode()


def load(path):
    s = importlib.util.spec_from_file_location('gen', path); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


def norm(c): return {'kind': str(c.get('kind') or 'other'), 'args': [str(a) for a in c['args']], 'stdin': enc(c.get('stdin')), 'files': {str(k): enc(v) for k, v in (c.get('files') or {}).items()}}


m = load(sys.argv[1]); a = [norm(c) for c in m.cases()]; b = [norm(c) for c in load(sys.argv[1]).cases()]
if a != b: sys.exit('cases() не повторяется')
json.dump(a, sys.stdout)
