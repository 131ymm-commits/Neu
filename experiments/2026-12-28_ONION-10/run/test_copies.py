"""Имена без подставленных типов и счёт копий — на примерах с известным ответом. python3 -B test_copies.py"""
import copies as C
H = "[5332fabd65cfc276]"
for a, b in ((f"serde{H}::read::peek::<serde{H}::read::Slice>", f"serde{H}::read::peek"), ("<alloc::vec::Vec<u8> as std::io::Write>::write_all", "<alloc::vec::Vec as std::io::Write>::write_all"), ("<str as core::fmt::Debug>::fmt",) * 2,
             ("core::sort::driftsort::<a::X, <[a::X]>::sort_by<<a::X>::f::{closure#0}>::{closure#0}, alloc::vec::Vec<a::X>>", "core::sort::driftsort"), ("<&mut s::Ser<&mut <v::Value as core::fmt::Display>::fmt::W, s::Pretty> as c::Serializer>::go", "<&mut s::Ser as c::Serializer>::go"),
             ("<[a::X]>::sort_by::<f>", "<[…]>::sort_by"), ("a::f::<fn(u8) -> u8>::{closure#0}", "a::f::{closure#0}"), ("<fn(u8) -> u8 as a::B>::g",) * 2, ("<a::B<{const}> as c::D<e::F>>::g::<16usize>", "<a::B as c::D>::g"), ("a::f::<b::G<c::H", "a::f::<b::G<c::H"), ("main",) * 2, ("a[1f]::b::<c[2]::D>::e", "a[1f]::b::e"), ("<[a[1f]::X] as c::D>::g", "<[…] as c::D>::g"), ("a::T::x-y",) * 2):
    assert C.plain(a) == b, (a, C.plain(a), b)
assert [C.CRATE.search(x)[1] for x in ("<a[1f]::B as c::D>::g", "gridcraft_engine[5332fabd65cfc27]::cmd::edit", "core::ptr::drop")] == ["a[1f]", "gridcraft_engine[5332fabd65cfc27]", "core"]
C.readable = lambda names: {n: n for n in names}      # имена в примере уже раскрыты
v = lambda t, n: (f"<v::Vec<{t}>>::push", n); one = {v("A", 10): 10, v("B", 30): 30, ("core::ptr::drop_glue::<A>", 5): 5, ("a::main", 100): 100}; two = {v("A", 10): 10, v("C", 20): 20, ("core::ptr::drop_glue::<C>", 5): 5, ("b::main", 50): 50}; got = C.count({"a": one, "b": two}, {**one, **two})
assert got["сумма по программам, байт"] == 230 and got["точный кусок"]["объединение, байт"] == 220 and got["исходная функция"]["объединение, байт"] == 200 and got["исходная функция"]["скольким нужно → [штук, байт]"] == {1: [4, 160], 2: [1, 40]}, got
assert got["та же подстановка"]["объединение, байт"] == 220 and got["внутри химеры"]["из них с теми же типами"] == 0 and got["внутри химеры"]["исходных функций и данных"] == 5 and got["внутри химеры"]["байт в копиях сверх самой большой"] == 30 and got["внутри химеры"]["уборка за типами, байт"] == 10 and got["внутри химеры"]["больше всего места в копиях"] == [["<v::Vec>::push", 3, 30]] and got["пакет"]["объединение, байт"] == 195, got
C.readable = lambda names: {n: n.split("@")[0] for n in names}      # один и тот же кусок, собранный в двух пакетах: имя с пометкой пакета
got = C.count({"a": {("f::<A>@x", 7): 7}, "b": {("f::<A>@y", 9): 9, ("f::<B>@y", 4): 4}}, {("f::<A>@x", 7): 7, ("f::<A>@y", 9): 9, ("f::<B>@y", 4): 4}); assert [got[k]["объединение, байт"] for k in ("точный кусок", "та же подстановка", "исходная функция")] == [20, 13, 13] and got["внутри химеры"]["из них с теми же типами"] == 7 and got["внутри химеры"]["байт в копиях сверх самой большой"] == 11, got
print("счёт копий верен")
