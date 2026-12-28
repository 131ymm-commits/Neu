#!/bin/bash
# Внутри контейнера: библиотеки системы, Rust, nextest, затем сам опыт. Чужой код собирается и запускается только здесь; секретов здесь нет.
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive LIBGL_ALWAYS_SOFTWARE=1; apt-get update -qq
P="ca-certificates curl git python3 build-essential pkg-config cmake ninja-build clang libclang-dev lld nasm yasm protobuf-compiler xvfb xauth fonts-dejavu-core libssl-dev zlib1g-dev libsqlite3-dev
 libgtk-3-dev libwebkit2gtk-4.1-dev libayatana-appindicator3-dev librsvg2-dev libxdo-dev libasound2-dev libjack-jackd2-dev libpulse-dev libudev-dev libdbus-1-dev libxkbcommon-dev libxkbcommon-x11-dev libwayland-dev
 libx11-dev libxcb1-dev libxcb-render0-dev libxcb-shape0-dev libxcb-xfixes0-dev libxcursor-dev libxrandr-dev libxi-dev libgl1-mesa-dev libegl1-mesa-dev libvulkan-dev mesa-vulkan-drivers libgl1-mesa-dri libva-dev libdrm-dev libgbm-dev
 libv4l-dev libfontconfig1-dev libfreetype-dev libavcodec-dev libavformat-dev libavutil-dev libavfilter-dev libavdevice-dev libswscale-dev libswresample-dev libcups2-dev libspeechd-dev libpipewire-0.3-dev"
apt-get install -y -qq --no-install-recommends $P > /tmp/apt.txt 2>&1 || for p in $P; do apt-get install -y -qq --no-install-recommends $p >> /tmp/apt.txt 2>&1 || echo "нет пакета $p"; done
curl -fsSL https://sh.rustup.rs | sh -s -- -y -q --profile minimal --default-toolchain stable > /dev/null 2>&1; . "$HOME/.cargo/env"
curl -fsSL https://get.nexte.st/latest/linux | tar zxf - -C /usr/local/bin
rustc --version; cargo nextest --version | head -1; git config --global advice.detachedHead false
if [ "$CLONE" = toy ]; then python3 -B /proba/test_layer.py; for m in who tests; do python3 -B /proba/test_chain.py "/work/toy-$m" "$m"; done; exit; fi          # игрушка вместо клона: вся цепочка на настоящем nextest
python3 -B /proba/layer.py "$CLONE" /work /out
