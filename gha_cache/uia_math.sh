# начало: пусто
# UIA-01, 29.12.2026: проверка доказательств на раннере. Mathlib доступна только отсюда; кеш задание не сохраняет (.save не кладёт).
# Пока доказательства не сходятся, задание ждёт моих исправлений в uia/ и проверяет снова: так не надо каждый раз качать Mathlib.
# Ждёт не дольше 50 минут без перемен.
set -euo pipefail
out=$PWD/$1; root=$PWD; w=$HOME/uia-work; mkdir -p "$w"
curl -sSfL -o "$w/lean.tar.zst" https://github.com/leanprover/lean4/releases/download/v4.37.0/lean-4.37.0-linux.tar.zst
tar -C "$w" --zstd -xf "$w/lean.tar.zst"; rm "$w/lean.tar.zst"
export PATH=$w/lean-4.37.0-linux/bin:$PATH; lean --version

say() {  # вывод — в ветку сразу, не дожидаясь конца задания
  cp "$w/check.txt" "$out/check.txt"
  for i in 1 2 3 4 5 6; do
    git -C "$root" fetch -q origin "$GITHUB_REF_NAME"
    rm -rf "$w/tree"; git -C "$root" worktree prune; git -C "$root" worktree add -q --detach "$w/tree" FETCH_HEAD
    mkdir -p "$w/tree/gha_out/uia_math"; cp "$w/check.txt" "$w/tree/gha_out/uia_math/check.txt"
    git -C "$w/tree" add gha_out/uia_math
    git -C "$w/tree" -c user.name=Claude -c user.email=noreply@anthropic.com commit -q -m "Доказательства УИА: вывод проверки на раннере" || return 0
    if git -C "$w/tree" push -q origin "HEAD:$GITHUB_REF_NAME"; then return 0; fi
    sleep $((RANDOM % 5 + 2))
  done
}

old=; since=$(date +%s)
while :; do
  git fetch -q origin "$GITHUB_REF_NAME"; new=$(git rev-parse FETCH_HEAD:uia)
  if [ "$new" != "$old" ]; then
    old=$new; since=$(date +%s)
    git archive FETCH_HEAD uia | tar -C "$w" -x
    if [ ! -d "$w/uia/math/.lake/packages/mathlib" ]; then (cd "$w/uia/math"; lake update 2>&1 | tail -3; lake exe cache get 2>&1 | tail -3; df -h ~ | tail -1); fi
    good=1; : > "$w/check.txt"
    for part in lean math; do
      echo "== $part, uia ${new:0:12}, $(date -u +%H:%M:%S)" >> "$w/check.txt"
      ( time bash "$w/uia/check.sh" $part ) >> "$w/check.txt" 2>&1 || { good=0; echo "НЕ СОШЛОСЬ" >> "$w/check.txt"; }
    done
    cat "$w/check.txt"; say
    if [ "$good" = 1 ]; then cp "$w/uia/math/lake-manifest.json" "$out/"; exit 0; fi
  fi
  if [ $(($(date +%s) - since)) -gt 3000 ]; then echo "50 минут без исправлений"; exit 1; fi
  sleep 10
done
