"""Внутри контейнера: одна команда оболочки для модели. Вход - JSON {"command", "timeout"} на stdin; текущий каталог хранится между командами."""
import json, os, signal, subprocess, sys, tempfile

HEAD, TAIL = 8000, 4000


def cut(s):
    return s if len(s) <= HEAD + TAIL else s[:HEAD] + f'\n... [{len(s) - HEAD - TAIL} characters cut] ...\n' + s[-TAIL:]


def main():
    q = json.load(sys.stdin); mark = os.environ.get('CWD_FILE', '/tmp/.cwd'); home = os.environ.get('WORK', '/work')
    try: cwd = open(mark).read().strip() or home
    except OSError: cwd = home
    if not os.path.isdir(cwd): cwd = home
    with tempfile.TemporaryFile() as f:
        p = subprocess.Popen(['bash', '-c', f"trap 'pwd > {mark}' EXIT\n{q['command']}\n"], cwd=cwd, stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, start_new_session=True)
        late = False
        try: code = p.wait(q.get('timeout', 60))
        except subprocess.TimeoutExpired: late = True; code = 124
        try: os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError: pass
        p.wait(); size = f.seek(0, 2); f.seek(0); text = f.read(2_000_000).decode('utf-8', 'replace')
    json.dump({'code': code, 'late': late, 'text': cut(text), 'size': size}, sys.stdout)


main()
