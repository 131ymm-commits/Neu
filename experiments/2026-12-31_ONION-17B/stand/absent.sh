#!/bin/sh
# Слова — как у bash, когда программы нет: другие подсказали бы, что её спрятали.
echo "bash: line 1: ${0##*/}: command not found" >&2
exit 127
