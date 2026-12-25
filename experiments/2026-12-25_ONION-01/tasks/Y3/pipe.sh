cat > .stream.yaml
shyaml get-value "$2" ${3+"$3"} < .stream.yaml | tr '\0' '\n' | nl -w1 -s' '
yamale -s "$1" .stream.yaml | grep "$(printf '\t')"
