T=$(mktemp); cat > "$T"; F=$(sed -n 's|^+++ b/\(.*\.rst\)$|\1|p' "$T")
P=$([ -z "$F" ] || rst-lint $F); [ -z "$P" ] || { ydiff -c always -p cat < "$T"; printf '%s\n\n' "$P"; }
echo "$(printf '%s' "$P" | grep -c .) new, 0 old"; [ -z "$P" ] || exit 2
