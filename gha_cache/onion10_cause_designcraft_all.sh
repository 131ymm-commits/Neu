#!/bin/bash
# кеш: o10-cause-designcraft-all
# ещё кеш: o10-designcraft
# вместе: 18
# начало: пусто
# ONION-10, проверка причины расхождения: раздельная designcraft, в списке которой изменено одно — версии 58 чужих пакетов, как в химере; те же спорные вопросы. Ответит как химера — причина названа верно. Кеш не сохраняется. Бесплатно. Попытка 1.
bash experiments/2026-12-28_ONION-10/run/box.sh "$1" "build.py cause designcraft anstyle=1.0.15 arrayvec=0.7.9 autocfg=1.5.2 block-buffer=0.12.3 brotli=9.1.6 brotli-decompressor=6.4.2 bumpalo=3.20.4 chrono=0.4.46 cipher=0.5.3 clap=4.6.10 clap_builder=4.6.10 clap_derive=4.6.9 cpufeatures=0.3.2 crc32fast=1.5.6 ctutils=0.4.9 encoding_rs=0.8.44 flate2=1.1.11 getrandom=0.4.4 hashbrown=0.17.2 hybrid-array=0.4.16 indexmap=2.15.0 itoa=1.0.19 libc=0.2.192 log=0.4.35 memchr=2.8.4 mio=1.2.6 moxcms=0.8.2 notify=9.0.1 pic-scale=0.7.15 postcard=1.2.0 regex=1.13.2 regex-automata=0.4.19 regex-syntax=0.8.12 roxmltree=0.21.3 rustc-hash=2.1.5 rustix=1.1.7 serde=1.0.230 serde_core=1.0.230 serde_derive=1.0.230 serde_spanned=1.1.3 sha2=0.11.3 siphasher=1.0.5 smallvec=1.16.7 toml_datetime=1.1.3+spec-1.1.0 toml_edit=0.25.22+spec-1.1.0 toml_parser=1.1.7+spec-1.1.0 toml_writer=1.2.0+spec-1.1.0 unicode-script=0.5.9 utf16_iter=1.1.0 utf8_iter=1.1.0 walkdir=2.5.1 winnow=1.0.5 zerocopy=0.8.66 zerocopy-derive=0.8.66 zeroize=1.9.2 zlib-rs=0.6.10 zune-core=0.5.5 zune-jpeg=0.5.17" "again.py designcraft 3 причина"
rm -f ~/neu-cache/.save          # готовый файл больше не нужен
