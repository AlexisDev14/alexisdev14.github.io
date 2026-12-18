#!/bin/bash
# Prélude d'un plan : ses K images « avant le début » (temps négatifs), rendues sans voix, pour qu'il joue déjà derrière
# la pancarte d'une relance (changement3.py --prelude). La scène garde son mouvement de repos (balancement, lumières) ;
# le cadrage de fin (M.finish) est tenu à celui de t = 0.
#   bash prelude3.sh <travail> <N> [K=60]  → <travail>/out/prelude_pN/still_-K….png
# Un correctif propre au prélude (ex. entrée en marche) se met dans <travail>/prelude_pN/scene.js après la copie.
set -e
W=$1; N=$2; K=${3:-60}; ICI=$(cd "$(dirname "$0")" && pwd)
P=$W/prelude_p$N
if [ ! -d "$P" ]; then cp -r "$W/p$N" "$P"; sed -i 's/M.finish(t);/M.finish(Math.max(t, 0));/' "$P/index.html"; fi
L=$(seq -$K -1 | paste -sd,)
rm -rf "$W/out/prelude_p$N"
node "$ICI/render.cjs" "$P" --out "$W/out" --name prelude_p$N --stills "$L" | tail -1
