# falling ПАПКА: копия clones, в которой u32_at падает там, где должна ответить «нет». Подключается командой source.
falling() {
  cp -r neu/clones "$1"
  sed -i 's/b\.get(at\.\.at\.checked_add(4)?)?\.try_into()\.ok()?/b[at..at + 4].try_into().unwrap()/' "$1/src/numbers.rt"
  [ "$(grep -c 'b\[at\.\.at + 4\]\.try_into()\.unwrap()' "$1/src/numbers.rt")" = 1 ] || echo "порча не сделана: $1"
}
