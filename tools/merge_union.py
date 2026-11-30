"""Одноразовый инструмент слияния веток 30.11.2026 (слово автора: «делаеш все сам. сливай»): сведение конфликтных блоков git.
Журналы, куда обе ветки только дописывали, сводятся объединением: сначала записи той стороны, что уже в main («их»), потом записи этой ветки («наши»).
  python3 tools/merge_union.py blocks <файл>                         — показать конфликтные блоки: строки и размеры сторон
  python3 tools/merge_union.py pick <ours|theirs> <файл> [...]       — в каждом блоке оставить одну сторону
  python3 tools/merge_union.py union <файл> [строка-разделитель]     — в каждом блоке: «их», затем разделитель, затем «наши»
Порядок «наши, разделитель, их» (ветка, влитая позже, — в конец) — render(..., 'union-ours-first', разделитель) из кода.
Файл читается из рабочего каталога (с метками <<<<<<< ======= >>>>>>>); вне блоков текст не меняется."""
import sys


def parse(path):
    """→ список кусков: ('text', строки) и ('conflict', наши, их)."""
    out, cur, ours, theirs, state = [], [], None, None, 'text'
    for line in open(path, encoding='utf-8').read().split('\n'):
        if state == 'text' and line.startswith('<<<<<<< '):
            out.append(('text', cur)); cur = []; ours = []; state = 'ours'
        elif state == 'ours' and line == '=======':
            theirs = []; state = 'theirs'
        elif state == 'theirs' and line.startswith('>>>>>>> '):
            out.append(('conflict', ours, theirs)); state = 'text'
        elif state == 'ours': ours.append(line)
        elif state == 'theirs': theirs.append(line)
        else: cur.append(line)
    assert state == 'text', f'{path}: незакрытый конфликтный блок'
    out.append(('text', cur)); return out


def render(chunks, how, divider=None):
    lines = []
    for c in chunks:
        if c[0] == 'text': lines += c[1]
        elif how == 'ours': lines += c[1]
        elif how == 'theirs': lines += c[2]
        elif how == 'union-ours-first': lines += c[1] + ([] if divider is None else [divider]) + c[2]   # «наши», разделитель, «их»
        else: lines += c[2] + ([] if divider is None else [divider]) + c[1]   # union: «их», разделитель (может быть пустой строкой), «наши»
    return '\n'.join(lines)


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'blocks':
        ch = parse(sys.argv[2]); n = 0
        for c in ch:
            if c[0] == 'text': n += len(c[1])
            else: print(f'блок после строки {n}: наших {len(c[1])}, их {len(c[2])}'); n += len(c[1]) + len(c[2]) + 3
    elif cmd == 'pick':
        for p in sys.argv[3:]:
            ch = parse(p); k = sum(1 for c in ch if c[0] == 'conflict'); open(p, 'w', encoding='utf-8').write(render(ch, sys.argv[2])); print(f'{p}: блоков {k}, оставлена сторона {sys.argv[2]}')
    elif cmd == 'union':
        p = sys.argv[2]; div = sys.argv[3] if len(sys.argv) > 3 else None
        ch = parse(p); k = sum(1 for c in ch if c[0] == 'conflict'); open(p, 'w', encoding='utf-8').write(render(ch, 'union', div)); print(f'{p}: блоков {k}, объединено')
