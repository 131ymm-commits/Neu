"""Внутри контейнера: правка файлов для модели (набор команд text_editor_20250728). Вход - JSON на stdin, выход - JSON {"ok", "text"}."""
import json, os, sys

MAX = 16_000


def view(q):
    p = q['path']
    if os.path.isdir(p):
        rows = []
        for root, dirs, files in os.walk(p):
            dirs[:] = sorted(d for d in dirs if not d.startswith('.') and d != '__pycache__')
            depth = os.path.relpath(root, p).count(os.sep) + (root != p)
            if depth >= 2: dirs[:] = []
            rows += [os.path.join(root, x) for x in sorted(files)] + [os.path.join(root, d) + '/' for d in dirs]
        return '\n'.join(sorted(rows)[:300]) or '(empty directory)'
    with open(p, encoding='utf-8', errors='replace') as f: lines = f.read().split('\n')
    a, b = 1, len(lines)
    if q.get('view_range'):
        a, b = q['view_range']; b = len(lines) if b == -1 else b
        if not (1 <= a <= b): raise ValueError(f'bad view_range {q["view_range"]}, the file has {len(lines)} lines')
    text = '\n'.join(f'{i:6}\t{s}' for i, s in enumerate(lines[a - 1:b], a))
    return text if len(text) <= MAX else text[:MAX] + f'\n... [cut: the file has {len(lines)} lines, use view_range to see the rest]'


def write(p, text):
    os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
    with open(p, 'w', encoding='utf-8') as f: f.write(text)


def do(q):
    c, p = q['command'], q['path']
    if c == 'view': return view(q)
    if c == 'create': write(p, q['file_text']); return f'File written: {p}'
    with open(p, encoding='utf-8') as f: text = f.read()
    if c == 'str_replace':
        old = q['old_str']; n = text.count(old) if old else 0
        if n != 1: raise ValueError(f'old_str occurs {n} times in {p}, it must occur exactly once')
        write(p, text.replace(old, q.get('new_str') or '', 1)); return f'Replaced one occurrence in {p}'
    if c == 'insert':
        lines = text.split('\n'); k = q['insert_line']
        if not 0 <= k <= len(lines): raise ValueError(f'insert_line must be between 0 and {len(lines)}')
        new = q.get('insert_text', q.get('new_str')) or ''; new = new[:-1] if new.endswith('\n') else new
        write(p, '\n'.join(lines[:k] + new.split('\n') + lines[k:])); return f'Inserted after line {k} of {p}'
    raise ValueError(f'unknown command {c!r}')


try: r = {'ok': True, 'text': do(json.load(sys.stdin))}
except KeyError as e: r = {'ok': False, 'text': f'missing parameter {e}'}
except (OSError, ValueError, TypeError) as e: r = {'ok': False, 'text': f'{type(e).__name__}: {e}'}
json.dump(r, sys.stdout)
