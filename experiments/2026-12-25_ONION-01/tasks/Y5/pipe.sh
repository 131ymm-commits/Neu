cfn-flip -j "$2" > .template.yaml || exit 2
yamale -s "$1" .template.yaml | grep "$(printf '\t')"
