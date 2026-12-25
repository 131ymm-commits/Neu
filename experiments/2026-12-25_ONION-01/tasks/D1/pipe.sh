for L in "$@"; do :; done
jtbl --csv | tr -d '\r' | sed '/^$/d' | cut -d, -f2- | paste -d, "$L" - | csvtomd
