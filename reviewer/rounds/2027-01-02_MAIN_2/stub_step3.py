"""Раунд MAIN 2. Шаг 3 очереди (совет против одного рецензента): сколько записей годится, какую разницу они покажут, сколько это стоит.
Запуск из корня репозитория: python3 -B <этот файл>. Файлов не пишет."""
import collections, math, re, subprocess
REV = 'ed840ab7'
t = subprocess.run(['git', '--no-optional-locks', 'show', REV + ':journal/ERRORS.md'], capture_output=True, text=True, check=True).stdout
L = [p for p in re.split(r'(?m)^(?=## ?№ ?\d+)', t) if re.match(r'## ?№', p)]
num = lambda p: int(re.match(r'## ?№ ?(\d+)', p).group(1))
doc = re.compile(r'REPORT|PREREG|отч[её]т|черновик|предрегистрац|PLAN|план опыта|замыс', re.I)
coun = re.compile(r'наш[её]л[аи]? (ли )?совет|совет \d+ (наш|пойм|указ|замет)|совет (наш|пойм|замет)|нашли (головы|скептик|формалист|инженер|интуит)|(скептик|формалист|инженер|интуит)[а-я ]{0,20}(наш|пойм|замет|указ)|заседани', re.I)
rev = re.compile(r'проверяющ|арбитр|рецензент|критик|линз|агент[а-я]* (наш|пойм|провер)|независим[а-я]+ (провер|агент|читат)', re.I)
c, rest = collections.Counter(), []
for p in L:
    k = 'не о документе' if not doc.search(p) else 'в записи назван совет' if coun.search(p) else 'назван проверяющий, критик, арбитр или линзы' if rev.search(p) else 'остальные'
    c[k] += 1
    if k == 'остальные': rest.append(num(p))
print('1. Записи ERRORS с номером на', REV, ':', len(L), dict(c))
EYE = [84, 94, 104, 124, 135, 136, 145, 152, 155, 161, 165, 167, 175, 195, 200, 205, 210, 213, 226, 231, 242, 243, 251, 256, 258, 259, 267, 367]
T = {num(p): re.sub(r'\s+', ' ', p.split('\n')[0]) for p in L}
print('   Из «остальных» глазами: ошибка в тексте черновика —', len(EYE), '(грубо, одним чтением заголовка и первого абзаца; записи других веток не считал)')
for n in EYE: print('     %s%s' % ('' if n in rest else '[не из «остальных»] ', T.get(n, '?')[:130]))

me, other = set(T), set()
for b in subprocess.run(['git', '--no-optional-locks', 'for-each-ref', '--format=%(refname:short)', 'refs/remotes/origin'], capture_output=True, text=True, check=True).stdout.split():
    r = subprocess.run(['git', '--no-optional-locks', 'show', b + ':journal/ERRORS.md'], capture_output=True, text=True)
    other |= {int(x) for x in re.findall(r'(?m)^## ?№ ?(\d+)', r.stdout)} - me
print('   Номеров, которых в этой ветке нет, а в других есть: %d (не читал); при той же доле годных — ещё около %d' % (len(other), round(len(other) * len(EYE) / len(L))))

def pw(N, d, delta):  # мощность точного знакового теста, двусторонний уровень 0,05; d — доля записей, где ветви разошлись
    p10, out = (d + delta) / 2, 0.0
    if p10 > d + 1e-12: return None
    B = lambda n, k, q: math.comb(n, k) * q ** k * (1 - q) ** (n - k)
    for m in range(1, N + 1):
        pm = B(N, m, d); q = p10 / d
        for k in range(m + 1):
            lo = min(k, m - k)
            pv = min(1.0, 2 * sum(B(m, j, .5) for j in range(lo + 1)))
            if pv <= .05: out += pm * B(m, k, q)
    return out
print('2. Наименьшая разница долей найденных ошибок, которую опыт увидит в 80 случаях из ста (точный знаковый тест, 0,05):')
for N in (28, 40, 100):
    for d in (.2, .3, .4):
        g = next((x / 100 for x in range(1, int(d * 100) + 1) if (pw(N, d, x / 100) or 0) >= .8), None)
        print('   записей %3d, ветви разошлись на %.0f %%: %s' % (N, 100 * d, 'никакую: даже если все расхождения в одну сторону' if g is None else '%.2f' % g))
print('   чтобы увидеть 0,08 (точность CVO-01) при 30 %% расхождений, нужно около %d записей' % round(2.8 ** 2 * (.3 - .08 ** 2) / .08 ** 2))
print('3. Цена второй половины по ценам вызова Opus medium в наших опытах:')
lo, hi = 212.78 / 2773, 13.02 / 100
print('   SELECT-01, повтор: 212,78 $ на 2773 вызова = %.3f; пилот SCORE-02: 13,02 $ на 100 = %.3f; SELECT-01C: 11,09 $ на 102 = %.3f' % (lo, hi, 11.09 / 102))
for n in (25, 28, 40):
    print('   черновиков %d, две ветви равной цены, в заседании 14–19 вызовов: %.0f–%.0f $ (без пилота и без длины самих черновиков)' % (n, n * 2 * 14 * lo, n * 2 * 19 * hi))
hk = 1.01 / 100
print('   то же на Haiku (пилот SCORE-02: 1,01 $ на 100 = %.3f): черновиков 28 — %.0f–%.0f $; но тогда вывод о Haiku, а не о нашем совете' % (hk, 28 * 2 * 14 * hk, 28 * 2 * 19 * hk))
print('4. Наклон по черновикам: ст. ошибка = разброс правды / (разброс заявок · √N); разброс правды взят 0,35')
for N in (28, 40):
    print('   черновиков %d: при разбросе заявок 0,1 — %.2f, при 0,2 — %.2f (в основе, §2: 0,07–0,08 на ста задачах по восемь планов — «мало»)' % (N, .35 / (.1 * N ** .5), .35 / (.2 * N ** .5)))
