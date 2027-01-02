# Ожидаемые значения — руками, мимо кода calib_split.
line = [(0.3, 1), (0.7, 1), (0.2, 0)]
rest = [(0.75, 1)] * 5 + [(0.9, 1), (0.6, 0)]
def st(r):
    n = len(r); b = sum((p - o) ** 2 for p, o in r) / n; c = sum(p for p, _ in r) / n; h = sum(o for _, o in r) / n
    return n, round(b, 4), round(c, 4), round(h, 4), round(c - h, 4)
print('ожидание линия', st(line)); print('ожидание остальная', st(rest)); print('ожидание вся', st(line + rest))
