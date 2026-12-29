#!/bin/bash
# кеш: o13-place-seek
# вместе: 20
# начало: пусто
# собрать: o10-photocraft o10-vectorcraft o10-filmcraft o10-wordcraft o10-gridcraft o10-soundcraft o10-lightcraft o10-designcraft o10-deckcraft o10-effectcraft o10-cadcraft o10-figcraft o10-texturecraft o10-materialcraft o10-loopcraft o10-stencilcraft o10-boxcraft o10-craft-anything o10-chimera3
# ONION-13, место. Р, Х и О: два вида, которые ищут повторы по всему образу; сборка в один поток, по четыре сразу. Бесплатно. Попытка 1.
GROUPS13=RXO KINDS=Tr OWN= bash experiments/2026-12-29_ONION-13/run/start.sh place "$1" 1
