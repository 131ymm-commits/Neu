L=warning; [ "$1" = --level ] && { L=$2; shift 2; }
csvtomd "$@" || exit 1
for F in "$@"; do case $F in *.csv) rst-lint --level "$L" "$F" > /dev/null || exit 2;; esac; done
