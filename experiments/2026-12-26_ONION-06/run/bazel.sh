# Внутри контейнера: Bazel с кешем в /work и куски опыта в дереве языка. Подключается командой source.
export USER=neu; mkdir -p "$HOME"
R=/rattle/rattle; cd $R
printf '%s\n' 'common --color=no --curses=no --show_progress_rate_limit=60' 'common --repository_cache=/work/bazel-repos' > user.bazelrc
bz() { timeout "${LIMIT:-6000}" /work/bin/bazel --output_user_root=/work/bazel "$@"; }
# куски кладутся в дерево языка заново: удалённый файл не должен остаться
lay() { rm -rf neu; mkdir neu; cp -r /proba/{BUILD.bazel,bodies.bzl,base,libraries,programs,clones,clones_rust} neu/; }
