remarshal -k -t yaml "$3" | sed "s/[\"']//g" > .in.yaml
yamale -s "$1" .in.yaml > .log || { grep "$(printf '\t')" .log | cut -f2; exit 1; }
remarshal -k -f yaml -t "$2" .in.yaml
