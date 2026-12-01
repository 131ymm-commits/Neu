"""Проверка вычистки выгрузки чата (journal/export_chat.py: SECRETS и redact). Запуск: python3 tools/test_export_redact.py
Зачем: 30.11.2026 правило идентификаторов Google Диска портило имена файлов с датой (ERRORS № 283, п. 2). Защиту личных данных
нельзя ослабить «на глаз», поэтому у правки есть контроли обоих знаков:
  положительные — строка вида идентификатора или ключа в разных окружениях обязана быть скрыта;
  отрицательные — имена файлов репозитория (git ls-files) обязаны остаться как есть;
  мутант — прежнее правило на тех же именах обязано ошибаться: иначе проверка ничего не меряет.
Строки вида ключей и идентификаторов собираются при запуске из кусков: в самом файле их нет."""
import ast, os, re, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
SRC = os.path.join(ROOT, 'journal', 'export_chat.py')
OLD_DRIVE = r'\b[01](?=[A-Za-z0-9_-]*[A-Z])(?=[A-Za-z0-9_-]*[a-z])[A-Za-z0-9_-]{24,43}\b'   # правило до 01.12.2026 — мутант
MARK = '[идентификатор Диска скрыт]'


def load():
    """export_chat.py исполняется при импорте (читает sys.argv), поэтому берём из его текста только SECRETS и redact."""
    ns = {'re': re}
    for node in ast.parse(open(SRC, encoding='utf-8').read()).body:
        if (isinstance(node, ast.Assign) and any(getattr(t, 'id', None) == 'SECRETS' for t in node.targets)) or \
           (isinstance(node, ast.FunctionDef) and node.name == 'redact'):
            exec(compile(ast.Module([node], []), SRC, 'exec'), ns)
    return ns['SECRETS'], ns['redact']


def fake_ids():
    """Строки вида идентификатора Диска (не настоящие): начинаются с 0 или 1, буквы в обоих регистрах, цифры, «-» и «_», длина 25–44."""
    body = 'aB3dE5fG7hJ9kL1mN2pQ4rS6tU8vW0xYzAbCdEfGhIjKl'
    return ['1' + body[:32], '1' + body[:43], '0' + body[:24], '1' + body[:10] + '-' + body[10:28] + '_' + body[28:32]]


def main():
    secrets, redact = load(); bad = []
    def check(name, ok, detail=''):
        print(('  ✓ ' if ok else '  ✗ ') + name + (f' — {detail}' if detail and not ok else '')); bad.append(name) if not ok else None
    # 1. положительные контроли: идентификатор скрыт в каждом окружении
    ctx = ['{}', 'папка {} на Диске', '«{}»', "'{}'", '({})', 'id={}', 'https://example.org/x/{}/view', 'строка\n{}\nстрока', 'имя-{}', '{}.']
    miss = [(c, i) for i in fake_ids() for c in ctx if i in redact(c.format(i))]
    check(f'идентификатор вида Диска скрыт в {len(ctx)} окружениях × {len(fake_ids())} строки', not miss, str(miss[:2]))
    url = 'https://drive.google.com/file/d/' + fake_ids()[0] + '/view'
    check('ссылка на файл Диска скрыта', fake_ids()[0] not in redact(url))
    check("параметр parentId скрыт", fake_ids()[1] not in redact("parentId = '" + fake_ids()[1] + "'"))
    keys = ['s' + 'k-' + 'A1b2C3d4E5f6G7h8I9j0', 'gh' + 'p_' + 'A1b2C3d4E5f6G7h8I9j0K1', 'KG' + 'AT_' + 'a1b2c3d4e5f6', 'a' + 'k-' + 'A1b2C3d4E5f6G7', 'a' + 's-' + 'A1b2C3d4E5f6G7']
    leak = [k for k in keys if k in redact('ключ ' + k + ' в тексте')]
    check(f'строки вида ключей скрыты ({len(keys)} форм)', not leak, str([k[:6] for k in leak]))
    # 2. отрицательные контроли: имена файлов репозитория не меняются
    paths = subprocess.run(['git', '-C', ROOT, 'ls-files'], capture_output=True, text=True, check=True).stdout.split('\n')
    paths = [p for p in paths if p]
    changed = [p for p in paths if redact(p) != p]
    check(f'имена файлов репозитория не меняются ({len(paths)} путей)', not changed, f'{len(changed)}: {changed[:3]}')
    known = ['docs/council/2026-11-12_PLATON-01-report_session43.md', 'docs/council/2026-11-13_PLATON-01R-report_session45.md',
             'docs/council/2026-11-29_CHILD-01R-lenses_session50.md', 'docs/prior_art/2026-11-21_AMD_memory_distillation.md']
    check('четыре имени, испорченные 30.11.2026, не меняются', all(redact(k) == k for k in known))
    # 3. мутант: прежнее правило на тех же входах обязано ошибаться
    old_changed = [p for p in paths if re.sub(OLD_DRIVE, MARK, p) != p]
    check(f'мутант (прежнее правило) портит имена файлов: {len(old_changed)} путей', len(old_changed) > 0 and all(re.sub(OLD_DRIVE, MARK, k) != k for k in known))
    def red_without_drive(t):   # мутант 2: то же без последнего правила (идентификаторы вида Диска)
        for pat, rep in secrets[:-1]: t = re.sub(pat, rep, t)
        return t
    check('мутант (без правила Диска) пропускает идентификатор: положительный контроль чувствителен', fake_ids()[0] in red_without_drive('папка ' + fake_ids()[0] + ' на Диске'))
    # 4. чем новое правило слабее прежнего: только кандидат сразу после «ГГГГ-» или «ГГГГ-ММ-»
    i = fake_ids()[0]
    check('оговорка записана честно: после «ГГГГ-» строка не скрывается (цена правки)', i in redact('2026-' + i) and i in redact('2026-11-' + i))
    check('после «ГГГГ-ММ-ДД » (с пробелом) идентификатор скрыт', i not in redact('2026-11-30 ' + i))
    print('проверка вычистки:', 'всё в порядке' if not bad else f'сбоев: {len(bad)}')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
