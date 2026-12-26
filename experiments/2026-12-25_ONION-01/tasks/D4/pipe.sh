T=$(mktemp); cat > "$T"; jtbl "$@" < "$T" || exit 1
grep -q '"patch"' "$T" || exit 0; echo
grep -o '"patch": *"[^"]*' "$T" | sed 's/^"patch": *"//' | while read -r P; do printf '%b\n' "$P"; done | ydiff -c always -p cat
