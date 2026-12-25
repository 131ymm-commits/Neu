F=$1; shift; D=$(cat)
for K; do printf '%s\n' "$D" | shyaml get-value -y "$K"; done | remarshal -k --yaml-tags --yaml-expand-aliases -f yaml -t "$F"
