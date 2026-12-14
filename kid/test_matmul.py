"""MATMUL: правда вторым способом (до прогона). Входы X раскодируются обратно в цифры, ответ считается простыми циклами Python,
без numpy-свёртки из kid/matmul.py; плюс положительные контроли: заглушка с известной ошибкой должна расходиться с правдой.
python3 kid/test_matmul.py"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import matmul as M

rng = np.random.default_rng(12345)
# dot: Σ a_t·b_t mod 10
for L in (1, 2, 7, 10, 20):
    X, Y = M.dot_batch(rng, 200, nd=L)
    assert X.shape == (L, 200, 20) and (X.sum(2) == 2).all()
    for n in range(200):
        a = [int(X[t, n, :10].argmax()) for t in range(L)]; b = [int(X[t, n, 10:20].argmax()) for t in range(L)]
        s = 0
        for t in range(L): s += a[t] * b[t]
        assert Y[n] == s % 10, (L, n)
# длина без nd — 1..7
Ls = {M.dot_batch(rng, 4)[0].shape[0] for _ in range(300)}
assert Ls == set(range(1, 8)), Ls
# mat: (A·B)[i][j] mod 10
for k in (2, 3):
    X, Y, q = M.mat_batch(rng, 500, k)
    T = k * k
    assert X.shape == (T, 500, 20 + T) and (X.sum(2) == 3).all()
    for n in range(500):
        A = [[0] * k for _ in range(k)]; Bm = [[0] * k for _ in range(k)]
        for s in range(T):
            i, c = divmod(s, k); A[i][c] = int(X[s, n, :10].argmax()); Bm[i][c] = int(X[s, n, 10:20].argmax())
            assert int(X[s, n, 20:].argmax()) == q[n]  # запрос — на каждом шаге один и тот же
        i, j = divmod(int(q[n]), k)
        s = 0
        for c in range(k): s += A[i][c] * Bm[c][j]
        assert Y[n] == s % 10, (k, n)
    # положительные контроли: B не транспонирована по ошибке (B[j][c] вместо B[c][j]) и запрос (j, i) вместо (i, j) — должны расходиться
    wrongT = wrongQ = 0
    for n in range(500):
        A = [[int(X[i * k + c, n, :10].argmax()) for c in range(k)] for i in range(k)]
        Bm = [[int(X[i * k + c, n, 10:20].argmax()) for c in range(k)] for i in range(k)]
        i, j = divmod(int(q[n]), k)
        wrongT += sum(A[i][c] * Bm[j][c] for c in range(k)) % 10 != Y[n]
        wrongQ += sum(A[j][c] * Bm[c][i] for c in range(k)) % 10 != Y[n]
    assert wrongT > 200 and wrongQ > 200, (k, wrongT, wrongQ)
print("MATMUL: правда совпала со вторым способом (dot — длины 1, 2, 7, 10, 20; mat2, mat3 — по 500 пар), заглушки с ошибкой расходятся")
