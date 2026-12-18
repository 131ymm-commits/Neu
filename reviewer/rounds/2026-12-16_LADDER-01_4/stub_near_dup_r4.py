# заглушка проверяющего (не файл области 4): кандидат 0 — почти «(a+b) mod 10» (совпадает, кроме a mod 50 = 0); остальные — разные простые
CANDIDATES = [("почти_сумма", lambda a, b: (a + b) % 10 if a % 50 else (a + b + 1) % 10)] + [(f"k{i}", (lambda i: lambda a, b: (a // 10 ** i + 7 * (b // 10 ** (i % 3)) + i) % 10)(i)) for i in range(9)]
def choose(novelty, chance): return [0, 1]
