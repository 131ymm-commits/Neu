#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Сборка компилятора языка Rattle из исходников на бесплатной машине Kaggle (процессор, 12 часов подряд).

Зачем: доказательства договоров (requires / ensures) умеет строить только полный компилятор, а готового
файла разработчики не дают: «Bootstrapping the compiler takes four to six hours on 12 cores with 32 GiB».
Здесь 4 ядра, поэтому идём по ступеням разработчиков (bootstrap.sh) до ступени 2 — первого полного
компилятора с проверкой доказательств, а если останется время — до ступени 3, она быстрее.
Каждая готовая ступень сразу кладётся в вывод; не успели — в вывод идёт папка работы, чтобы продолжить.

Чужой код собирается и выполняется только на этой машине. Ключей и личных данных здесь нет.
"""
import json
import os
import shutil
import signal
import subprocess
import sys
import threading
import time

REPO = 'https://github.com/anthropics/rattle'
COMMIT = '3237c1496bb7566637d2bacf51c67d8c984d4e56'      # «Initial release», 17.12.2026
OUT = '/kaggle/working' if os.path.isdir('/kaggle/working') else os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else 'out')
TOP = '/tmp/rattle'
LIMIT = int(os.environ.get('BUILD_LIMIT_S', 40800))      # 11 ч 20 мин из 12 ч: остаток — на упаковку
T0 = time.time()
LOG = open(os.path.join(OUT, 'build.log'), 'a', encoding='utf-8', buffering=1)
steps = {}


def say(*words):
    line = f'[{int(time.time() - T0):6d} с] ' + ' '.join(str(w) for w in words)
    print(line, flush=True)
    LOG.write(line + '\n')


def memory():
    d = {}
    for line in open('/proc/meminfo'):
        k, v = line.split(':')
        d[k] = int(v.split()[0]) / 1048576
    return d['MemTotal'], d['MemTotal'] - d['MemAvailable']


def save():
    json.dump(steps, open(os.path.join(OUT, 'steps.json'), 'w'), ensure_ascii=False, indent=1)


def run(name, script, limit=None):
    """Один шаг в bash; возвращает True, если закончился сам и без ошибки."""
    left = LIMIT - (time.time() - T0)
    limit = min(limit or left, left)
    if limit < 60:
        steps[name] = {'итог': 'не начат: нет времени'}
        save()
        return False
    say('шаг', name, '— не дольше', int(limit), 'с')
    peak, t = [0.0], time.time()
    p = subprocess.Popen(['bash', '-euo', 'pipefail', '-c', script], stdout=LOG, stderr=subprocess.STDOUT,
                         stdin=subprocess.DEVNULL, start_new_session=True, env=ENV)
    done = threading.Event()

    def watch():
        n = 0
        while not done.wait(5):
            peak[0] = max(peak[0], memory()[1])
            n += 1
            if n % 60 == 0:
                say(f'   идёт {name}: {int(time.time() - t)} с, занято {memory()[1]:.1f} ГБ, загрузка {os.getloadavg()[0]:.1f}')
    w = threading.Thread(target=watch, daemon=True)
    w.start()
    try:
        code = p.wait(timeout=limit)
        end = 'готово' if code == 0 else f'ошибка {code}'
    except subprocess.TimeoutExpired:
        end = 'не успели'
    try:
        os.killpg(p.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    p.wait()
    done.set()
    steps[name] = {'итог': end, 'секунд': round(time.time() - t), 'память, ГБ, наибольшая': round(peak[0], 1)}
    save()
    say('шаг', name, steps[name])
    return end == 'готово'


def keep(path, name):
    """Готовый файл — сжатым в вывод."""
    subprocess.run(['bash', '-c', f'zstd -q -T0 -10 -f {path} -o {OUT}/{name}.zst || gzip -c {path} > {OUT}/{name}.gz'], check=False)
    say('в выводе:', name, os.path.getsize(path), 'байт до сжатия')


ENV = {k: v for k, v in os.environ.items() if not k.startswith(('KAGGLE', 'PYTHON'))}
ENV.update(HOME='/tmp/home', CARGO_HOME='/tmp/cargo', RUSTUP_HOME='/tmp/rustup', LC_ALL='C',
           PATH='/tmp/cargo/bin:' + os.environ.get('PATH', ''))
os.makedirs('/tmp/home', exist_ok=True)
total, used = memory()
steps['машина'] = {'ядер': os.cpu_count(), 'память, ГБ': round(total, 1), 'занято до начала': round(used, 1),
                   'avx2': ' avx2 ' in open('/proc/cpuinfo').read(),
                   'место в /tmp, ГБ': round(shutil.disk_usage('/tmp').free / 2**30, 1),
                   'место в выводе, ГБ': round(shutil.disk_usage(OUT).free / 2**30, 1)}
say(steps['машина'])

HEAD = f'cd {TOP}/rattle\nsource bootstrap/steps.sh\nexport ANTT_CACHE_DIR=$PWD/build/stage1/antt-cache\n'
ok = run('исходники', f'''
bash --version | head -1; sort --version | head -1; gcc --version | head -1; which zstd rustup cargo || true
git init -q {TOP}; cd {TOP}; git remote add origin {REPO}
git fetch -q --depth 1 origin {COMMIT}; git checkout -q FETCH_HEAD; git rev-parse HEAD
''', 1800)
ok = ok and run('инструменты Rust', f'''
command -v rustup || (curl -sSf --retry 5 https://sh.rustup.rs | sh -s -- -y --profile minimal --default-toolchain none --no-modify-path)
cd {TOP}/antt; rustup show active-toolchain || rustup toolchain install; rustup target add x86_64-unknown-linux-musl; rustc --version
''', 1800)
ok = ok and run('ступень 0: AnTT', HEAD + '''
mkdir -p build/stage{1..5}
build_antt
generate_sources
bootstrap/mounts/generate.sh
antt --version || true
''')
if ok:
    keep(f'{TOP}/rattle/build/cargo/release/antt', 'antt')
ok1 = ok and run('ступень 1: AnTT собирает компилятор', HEAD + 'compile_with_antt build/stage1/bootstrap\n')
if ok1:
    keep(f'{TOP}/rattle/build/stage1/bootstrap', 'stage1_bootstrap')
ok2 = ok1 and run('ступень 2: полный компилятор', HEAD + '''
compile_with_prover build/stage1/bootstrap build/stage2
build_image
link build/stage1/bootstrap build/stage2 rattle --image $image
sha256sum build/stage2/rattle
''')
if ok2:
    keep(f'{TOP}/rattle/build/stage2/rattle', 'stage2_rattle')
ok3 = ok2 and run('ступень 3: быстрый компилятор', HEAD + '''
optimize build/stage2/rattle build/stage3
link build/stage2/rattle build/stage3 rattle --image $image
sha256sum build/stage3/rattle
''')
if ok3:
    keep(f'{TOP}/rattle/build/stage3/rattle', 'stage3_rattle')
if ok and not ok3:                                       # чтобы продолжить с этого места в следующем прогоне
    part = 'stage2 build/cargo' if ok1 else 'stage1/bootstrap.work build/stage1/bootstrap.crates'
    run_pack = subprocess.run(['bash', '-c', f'cd {TOP}/rattle && du -sh build/* | tail -20 && '
                               f'tar -cf - build/{part} | zstd -q -T0 -3 -f -o {OUT}/unfinished.tar.zst; ls -la {OUT}'],
                              capture_output=True, text=True, timeout=2000)
    say(run_pack.stdout[-1500:], run_pack.stderr[-800:])
save()
say('конец', steps)
