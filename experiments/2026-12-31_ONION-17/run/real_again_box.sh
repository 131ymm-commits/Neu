#!/bin/bash
# Внутри коробки: собрать программу и отдать её наружу.
set -eo pipefail
cp -r /w/targz /scratch/p; cd /scratch/p
cargo build --offline -q
cp target/debug/targz /w/targz.bin
