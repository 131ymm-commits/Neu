#!/usr/bin/env python3
"""ТЕНЗОР-01: внешние клетки из FormalBook (глава 1, «Six proofs of the infinity of primes»).

Второй способ проверки разметки областей: доказательства написаны не нами, область задана книгой
(Aigner, Ziegler). Код FormalBook (Apache 2.0) в репозиторий Neu не копируется: раннер берёт
`mo271/FormalBook` на закреплённом коммите, этот скрипт превращает главу в обычный файл Lean
(без `module`, `public import`, `@[expose] public section`), заворачивает её в пространство имён
клетки и дописывает обёртку — вывод формулировки строки `Tensor.Rows.InfPrimes` из теоремы книги.
Пять файлов — по одному на доказательство, в каждом своё пространство имён.

С попытки 5 каждый файл берёт из главы не всё, а преамбулу, свою секцию («### …») и однострочные
команды (`open`, `notation`, `variable`, …) из секций перед ней; приложение главы отбрасывается.
Причина — попытка 4: под mathlib v4.36.0 в главе две ошибки вне доказательств пяти клеток (строка 234 —
инфраструктура четвёртого доказательства, строки 904–945 — приложение), и файл целиком не собирался.

Запуск: formalbook_cells.py Chapter_01.lean ПАПКА_ВЫВОДА
"""
import re
import sys
from pathlib import Path

HEAD = """import Tensor

/-! TENSOR
row: InfPrimes
domain: {domain}
ns: Tensor.External.{ns}
thm: Tensor.External.{ns}.cell
idea: {idea}
source: FormalBook (mo271/FormalBook, коммит {commit}, Apache 2.0), FormalBook/Chapter_01.lean, теорема {thm}; обёртка — Neu
expect: {expect}
role: внешняя клетка: доказательство написано не нами, область задана книгой
-/

namespace Tensor.External.{ns}

"""

WRAP = {
    "FB1": ("nt", "infinity_of_primes₁", "Евклид: наименьший простой делитель 1 + ∏ S", "accept", """
theorem cell : Tensor.Rows.InfPrimes := by
  intro n
  obtain ⟨p, hp, hpS⟩ := infinity_of_primes₁ ((Finset.range n).filter Nat.Prime)
    (fun q hq => (Finset.mem_filter.mp hq).2)
  refine ⟨p, ?_, hp⟩
  by_contra hlt
  push_neg at hlt
  exact hpS (Finset.mem_filter.mpr ⟨Finset.mem_range.mpr hlt, hp⟩)
"""),
    "FB3": ("groups", "infinity_of_primes₃", "Мерсенн + Лагранж: порядок двойки делит q − 1", "accept", """
theorem cell : Tensor.Rows.InfPrimes := by
  intro n
  by_contra hcon
  push_neg at hcon
  have hlt : ∀ q, Nat.Prime q → q < n := fun q hq => by
    by_contra h
    push_neg at h
    exact hcon q h hq
  have h2 : 2 ∈ (Finset.range n).filter Nat.Prime :=
    Finset.mem_filter.mpr ⟨Finset.mem_range.mpr (hlt 2 Nat.prime_two), Nat.prime_two⟩
  apply infinity_of_primes₃
  refine ⟨((Finset.range n).filter Nat.Prime).max' ⟨2, h2⟩,
    (Finset.mem_filter.mp (Finset.max'_mem _ _)).2, fun q hq => ?_⟩
  exact Finset.le_max' _ q (Finset.mem_filter.mpr ⟨Finset.mem_range.mpr (hlt q hq), hq⟩)
"""),
    # FB4: ожидание «compile» с попытки 5 — в секции четвёртого доказательства под mathlib v4.36.0 ошибка
    # (строка 234 главы после преобразования попытки 4, `norm_invRealHom_prime_lt_one`); кроме того, в
    # замыкании — Nat.exists_infinite_primes (глава, стр. 202), т. е. и собранная клетка была бы forbidden.
    "FB4": ("analysis", "infinity_of_primes₄", "Эйлер: log x ≤ π(x) + 1, π(x) → ∞", "compile", """
theorem cell : Tensor.Rows.InfPrimes := by
  intro n
  by_contra hcon
  push_neg at hcon
  have hb : ∀ m, Nat.primeCounting m ≤ n := by
    intro m
    have hsub : (Finset.range (m + 1)).filter Nat.Prime ⊆ Finset.range n := by
      intro q hq
      rw [Finset.mem_filter] at hq
      rw [Finset.mem_range]
      by_contra h
      push_neg at h
      exact hcon q h hq.2
    have hc : Nat.primeCounting m = ((Finset.range (m + 1)).filter Nat.Prime).card := by
      rw [Nat.primeCounting, Nat.primeCounting', Nat.count_eq_card_filter_range]
      try (congr 1; ext; simp)
    rw [hc]
    exact (Finset.card_le_card hsub).trans (Finset.card_range n).le
  obtain ⟨m, hm⟩ := (Filter.tendsto_atTop.mp infinity_of_primes₄ (n + 1)).exists
  exact absurd (hb m) (by omega)
"""),
    "FB5": ("topology", "infinity_of_primes₅", "Фюрстенберг: топология арифметических прогрессий на ℤ", "accept", """
theorem cell : Tensor.Rows.InfPrimes := by
  intro n
  obtain ⟨p, hp, hlt⟩ := infinity_of_primes₅.exists_gt n
  exact ⟨p, hlt.le, hp⟩
"""),
    "FB6": ("analysis", "infinity_of_primes₆", "ряд обратных простых расходится (в книге — ссылка на теорему mathlib)", "forbidden", """
theorem cell : Tensor.Rows.InfPrimes := by
  intro n
  by_contra hcon
  push_neg at hcon
  have hconst : ∀ m ≥ n,
      ∑ p ∈ Finset.filter (fun p ↦ Nat.Prime p) (Finset.range m), 1 / (p : ℝ) =
      ∑ p ∈ Finset.filter (fun p ↦ Nat.Prime p) (Finset.range n), 1 / (p : ℝ) := by
    intro m hm
    congr 1
    ext q
    simp only [Finset.mem_filter, Finset.mem_range]
    constructor
    · rintro ⟨h1, h2⟩
      refine ⟨?_, h2⟩
      by_contra h
      push_neg at h
      exact hcon q h h2
    · rintro ⟨h1, h2⟩
      exact ⟨by omega, h2⟩
  have hev := (Filter.tendsto_atTop.mp infinity_of_primes₆
    (∑ p ∈ Finset.filter (fun p ↦ Nat.Prime p) (Finset.range n), 1 / (p : ℝ) + 1)).and
    (Filter.eventually_ge_atTop n)
  obtain ⟨m, hm1, hm2⟩ := hev.exists
  try simp only at hm1
  linarith [hconst m hm2]
"""),
}


def transform(src: str) -> str:
    """Глава как обычный файл; пространства имён и секции, открытые в главе и не закрытые
    (в главе 1 — `namespace Asymptotics`), закрываются в конце, до обёртки."""
    out, stack = [], []
    for line in src.splitlines():
        s = line.strip()
        if s == "module" or s.startswith("public import ") or s.startswith("import "):
            continue
        if re.fullmatch(r"(@\[expose\]\s*)?public section", s):
            continue
        m = re.match(r"(namespace|section|noncomputable section)\b\s*(\S*)", s)
        if m:
            stack.append(m.group(2) if m.group(1) == "namespace" else (m.group(2) or ""))
        elif re.match(r"end\b", s) and stack:
            stack.pop()
        out.append(line)
    for name in reversed(stack):
        out.append(f"end {name}".rstrip())
    return "\n".join(out) + "\n"


# секция главы (заголовок «### …») → клетка; приложение («### Appendix…») не входит ни в одну
SECTION_OF = {"Euclid": "FB1", "Second": "FB2", "Third": "FB3", "Fourth": "FB4", "Fifth": "FB5",
              "Sixth": "FB6", "Appendix": None}
COMMAND_RE = re.compile(r"(open|local notation|notation|scoped notation|variable|set_option|attribute|"
                        r"local infix|infix|local macro|macro)\b")


def split_sections(src: str):
    """Преамбула и секции главы. Секция начинается строкой `/-!` перед заголовком «### …»
    и идёт до начала следующей секции."""
    lines = src.splitlines()
    starts = []
    for i, line in enumerate(lines):
        m = re.match(r"###\s+(\S+)", line.strip())
        if not m:
            continue
        j = i
        while j >= 0 and not lines[j].lstrip().startswith("/-!"):
            j -= 1
        if j < 0:
            raise SystemExit(f"нет /-! перед заголовком: {line}")
        key = m.group(1).rstrip("'s").rstrip(":")
        starts.append((j, key))
    pre = lines[:starts[0][0]]
    secs = []
    for k, (j, key) in enumerate(starts):
        end = starts[k + 1][0] if k + 1 < len(starts) else len(lines)
        secs.append((SECTION_OF.get(key, "?" + key), lines[j:end]))
    return pre, secs


def cell_body(pre, secs, ns: str) -> str:
    """Преамбула + однострочные команды секций до своей + своя секция."""
    out = list(pre)
    for owner, body in secs:
        if owner == ns:
            out += body
            break
        out += [ln for ln in body if COMMAND_RE.match(ln)]
    else:
        raise SystemExit(f"секции {ns} в главе нет")
    return transform("\n".join(out))


def main() -> int:
    chapter, outdir, commit = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
    pre, secs = split_sections(chapter.read_text(encoding="utf-8"))
    owners = [o for o, _ in secs]
    if any(o is not None and o.startswith("?") for o in owners):
        raise SystemExit(f"неизвестные секции: {owners}")
    outdir.mkdir(parents=True, exist_ok=True)
    for ns, (domain, thm, idea, expect, wrap) in WRAP.items():
        body = cell_body(pre, secs, ns)
        text = (HEAD.format(domain=domain, ns=ns, thm=thm, idea=idea, expect=expect, commit=commit)
                + body + "\n" + wrap.lstrip("\n") + f"\nend Tensor.External.{ns}\n")
        (outdir / f"formalbook_{ns}.lean").write_text(text, encoding="utf-8")
    print(f"внешних клеток: {len(WRAP)} → {outdir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
