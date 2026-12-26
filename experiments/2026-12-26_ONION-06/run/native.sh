#!/bin/bash
# Проба на стенде, не итог. Справочник языка разрешает диалекту Rust подключить законы сравнения отдельно
# (core::lang::rust::native). Помогает ли это двум проверкам имени, если текст функций не трогать?
# Берётся контроль clones_rust, в каждый модуль добавляется строка use.
set -uo pipefail
TO=${TO:-/out}; mkdir -p "$TO"
source /proba/run/bazel.sh; lay
cp -r neu/clones_rust neu/clones_native
sed -i 's/clones_rust/clones_native/' neu/clones_native/BUILD.bazel
sed -i -E 's/^pub mod (v_id|a_id) \{$/&\n    use core::lang::rust::native::{Eq, Ord, PartialEq, PartialOrd};/' neu/clones_native/src/names.rt
diff neu/clones_rust/src/names.rt neu/clones_native/src/names.rt > "$TO/what_changed.txt"
code=0; bz build //neu/clones_native:clones_native < /dev/null > /tmp/native.txt 2>&1 || code=$?
grep -vE '^(Loading|Analyzing|Computing|DEBUG|INFO)' /tmp/native.txt | head -c 30000 > "$TO/said.txt"; echo "код $code" >> "$TO/said.txt"
