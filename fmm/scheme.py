"""FMM-01: схемы умножения матриц как разложения тензора ⟨n,m,p⟩ (слова автора 15.12.2026: «хм умножение больших матриц. давай пробовать»).
C = A·B, A — n×m, B — m×p, C — n×p. Схема ранга R — R произведений M_r = (Σ u_r[ij]·a_ij)·(Σ v_r[jk]·b_jk), c_ik = Σ_r w_r[ik]·M_r.
Верна, если Σ_r u_r[ij]·v_r[j'k]·w_r[i'k'] = [j = j'][i = i'][k = k'] для всех индексов (над Z2 — по модулю 2).
Над Z2 слагаемое — тройка битовых масок (a, b, c): бит i·m+j у a, j·p+k у b, i·p+k у c.
Правда — от кода, двумя способами: (1) тензор схемы совпадает с тензором умножения точно; (2) схема как алгоритм перемножает
случайные матрицы так же, как A @ B."""
import numpy as np


def target(n, m, p):
    """Тензор умножения матриц: T[(i,j), (j,k), (i,k)] = 1."""
    T = np.zeros((n * m, m * p, n * p), np.int64)
    for i in range(n):
        for j in range(m):
            for k in range(p): T[i * m + j, j * p + k, i * p + k] = 1
    return T


def standard(n, m, p):
    """Школьный алгоритм: n·m·p умножений a_ij·b_jk."""
    return [(1 << (i * m + j), 1 << (j * p + k), 1 << (i * p + k)) for i in range(n) for j in range(m) for k in range(p)]


def bits(x, L): return np.array([(x >> t) & 1 for t in range(L)], np.int64)


def tensor_z2(terms, n, m, p):
    if not terms: return np.zeros((n * m, m * p, n * p), np.int64)
    U = np.array([bits(a, n * m) for a, _, _ in terms]); V = np.array([bits(b, m * p) for _, b, _ in terms]); W = np.array([bits(c, n * p) for _, _, c in terms])
    return np.einsum("rx,ry,rz->xyz", U, V, W) % 2


def check_z2(terms, n, m, p):
    """Способ 1: тензор схемы по модулю 2 равен тензору умножения."""
    return bool(np.array_equal(tensor_z2(terms, n, m, p), target(n, m, p)))


def apply_z2(terms, A, B, n, m, p):
    """Способ 2: схема как алгоритм над Z2 — R произведений, затем сборка C."""
    a = A.reshape(-1) % 2; b = B.reshape(-1) % 2; C = np.zeros(n * p, np.int64)
    for u, v, w in terms:
        M = (int((a * bits(u, n * m)).sum()) % 2) * (int((b * bits(v, m * p)).sum()) % 2)
        C = (C + M * bits(w, n * p)) % 2
    return C.reshape(n, p)


def check_z2_random(terms, n, m, p, trials=64, seed=0):
    r = np.random.default_rng(seed)
    for _ in range(trials):
        A = r.integers(0, 2, (n, m)); B = r.integers(0, 2, (m, p))
        if not np.array_equal(apply_z2(terms, A, B, n, m, p), (A @ B) % 2): return False
    return True


def tensor_int(U, V, W):
    """Схема над Z: U[R, nm], V[R, mp], W[R, np] — целые коэффициенты."""
    return np.einsum("rx,ry,rz->xyz", np.asarray(U, np.int64), np.asarray(V, np.int64), np.asarray(W, np.int64))


def check_int(U, V, W, n, m, p): return bool(np.array_equal(tensor_int(U, V, W), target(n, m, p)))


def strassen():
    """Штрассен (1969), над Z: 7 произведений для 2×2. Индексы: a11 a12 a21 a22 → 0 1 2 3 (так же b и c)."""
    U = [[1, 0, 0, 1], [0, 0, 1, 1], [1, 0, 0, 0], [0, 0, 0, 1], [1, 1, 0, 0], [-1, 0, 1, 0], [0, 1, 0, -1]]
    V = [[1, 0, 0, 1], [1, 0, 0, 0], [0, 1, 0, -1], [-1, 0, 1, 0], [0, 0, 0, 1], [1, 1, 0, 0], [0, 0, 1, 1]]
    W = [[1, 0, 0, 1], [0, 0, 1, -1], [0, 1, 0, 1], [1, 0, 1, 0], [-1, 1, 0, 0], [0, 0, 0, 1], [1, 0, 0, 0]]
    return np.array(U), np.array(V), np.array(W)


def to_z2(U, V, W):
    m2 = lambda row: sum(1 << t for t, x in enumerate(row) if x % 2)
    return [(m2(u), m2(v), m2(w)) for u, v, w in zip(U, V, W)]
