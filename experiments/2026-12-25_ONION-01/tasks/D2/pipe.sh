U=; for A in "$@"; do [ "$A" = -u ] && U=-u; O=$N; N=$A; done
T=$(mktemp -d); csvtomd "$O" > "$T/a"; csvtomd "$N" > "$T/b"
diff -u --label "$O" --label "$N" "$T/a" "$T/b" > "$T/d"; R=$?; ydiff $U -c always -p cat < "$T/d"; exit $R
