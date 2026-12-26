cfn-flip -j "$1" > /dev/null || exit 2
remarshal -k -t json --indent 2 "$2" | sed -E '1s/.*/[/; $s/.*/]/; s/^  ("[^"]+"): (.*[^,])(,?)$/  {\n    "ParameterKey": \1,\n    "ParameterValue": \2\n  }\3/'
