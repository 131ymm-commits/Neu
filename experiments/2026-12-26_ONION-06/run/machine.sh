#!/bin/bash
# На раннере: исходники языка по точному адресу и контейнер. Подключается командой source; даёт функцию inside.
C=3237c1496bb7566637d2bacf51c67d8c984d4e56      # github.com/anthropics/rattle, «Initial release», 17.12.2026
K=$HOME/neu-cache; mkdir -p "$K"
D=$PWD/experiments/2026-12-26_ONION-06
nproc; free -g | sed -n 1,2p; df -h | grep -E ' /(mnt)?$' || true
if [ ! -d "$HOME/rattle/.git" ]; then
  git init -q "$HOME/rattle"; git -C "$HOME/rattle" remote add origin https://github.com/anthropics/rattle
  git -C "$HOME/rattle" fetch -q --depth 1 origin $C; git -C "$HOME/rattle" checkout -q FETCH_HEAD
fi
git -C "$HOME/rattle" rev-parse HEAD | tee "$HOME/rattle/COMMIT"
IMAGE=rust:1-bookworm
docker pull -q $IMAGE
# Чужой код видит только эти папки: ни репозитория, ни ключа GitHub внутри нет.
EXTRA=()
inside() {
  docker run --rm ${EXTRA[@]+"${EXTRA[@]}"} --user "$(id -u):$(id -g)" -e HOME=/tmp/home -e JOBS -e JOB_MEMORY -e LIMIT --tmpfs /tmp:exec,mode=1777,size=${TMP_SIZE:-6g} \
    -v "$HOME/rattle:/rattle" -v "$K:/work" -v "$D:/proba:ro" -v "$OUT:/out" $IMAGE bash -c 'mkdir -p $HOME; exec bash "$@"' _ "$@"
}
