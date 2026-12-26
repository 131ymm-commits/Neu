B=$1; shift; T=$(mktemp); jtbl --csv < "$B" | tr -d '\r"' | awk -F, 'NF > 5 { print $4 " " $2 ":" $1 " " $5 }' > "$T"
rst-lint "$@" > "$T.all"; grep -vxFf "$T" "$T.all"; R=$?
echo "$(grep -cvxFf "$T" "$T.all") new, $(grep -cxFf "$T" "$T.all") known, 0 fixed"; [ "$R" = 1 ] || exit 2
