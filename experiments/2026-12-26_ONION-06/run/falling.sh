# Контроли второй половины договора: копии clones, в которых u32_at из lightcraft при чтении за концом данных вместо
# ответа «нет» падает (falling) или зависает (spinning). Подключается командой source; половина без #![total] — half.
falling() {                                             # срез по скобкам и unwrap вместо get и ?
  cp -r neu/clones "$1"
  sed -i 's/b\.get(at\.\.at\.checked_add(4)?)?\.try_into()\.ok()?/b[at..at + 4].try_into().unwrap()/' "$1/src/numbers.rt"
  [ "$(grep -c 'b\[at\.\.at + 4\]\.try_into()\.unwrap()' "$1/src/numbers.rt")" = 1 ] || echo "порча не сделана: $1"
}
spinning() {                                            # пустой цикл, который не кончится, если место чтения за концом
  cp -r neu/clones "$1"
  sed -i 's/^\( *\)Some(u32::from_le_bytes/\1while at > b.len() {}\n&/' "$1/src/numbers.rt"
  [ "$(grep -c '^ *while at > b\.len() {}$' "$1/src/numbers.rt")" = 1 ] || echo "порча не сделана: $1"
}
half() {                                                # та же копия без строки #![total]: договор «верен, если вернула ответ»
  cp -r "$1" "$1_half"; sed -i '/^#!\[total\]$/d' "$1_half/src/lib.rt"
  ! grep -q '^#!\[total\]' "$1_half/src/lib.rt" || echo "строка осталась: $1_half"
}
