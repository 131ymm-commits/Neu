T=$(cfn-flip -j) || exit 2
printf '%s\n' "$T" | shyaml get-value ${2+"$2"} | grep -F -- "$1"
