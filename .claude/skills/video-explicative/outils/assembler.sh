#!/bin/bash
# Le python3 système (/usr/bin) a numpy ; un autre python3 placé avant dans le PATH (routines) ne l'a pas.
export PATH="/usr/bin:$PATH"
# Vidéo complète : les plans (6 d'ordinaire ; leur nombre est celui de durees.json) bout à bout, voix off et bruitages compris, en UN fichier.  Usage : assembler.sh <dossier_video> [sortie.mp4]
# Lit <dossier_video>/out/p1/p1_final.mp4 … p6_final.mp4 (dans l'ordre ; tous doivent exister) et écrit par défaut
# <dossier_video>/out/video_complete.mp4 : image des plans recopiée telle quelle (sans réencodage), son AAC 192k stéréo ramené à −14 LUFS
# (VOIX_LUFS de sfx_lib), crête −1 dBFS. Les plans se raccordent tels quels : le rideau et ses bruitages enjambent déjà les coupes.
# Puis la conclusion Clark (outils/conclusion/conclusion.mp4, 5 s, son ramené au niveau de la vidéo) est collée à la fin : toute vidéo complète
# (et donc sa version sous-titrée, faite à partir d'elle, sans sous-titre sur la conclusion) se termine par elle.
# Contrôle à la fin : verifier.sh (durée attendue = somme des 6 plans + conclusion, son avec voix).
set -eo pipefail
OUT="$(cd "$(dirname "$0")" && pwd)"; V="$(cd "$1" && pwd)"; S="${2:-$V/out/video_complete.mp4}"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
ENTREES=(); FILTRE=""; ATTENDU=0
NP=$(python3 -c "import json,sys;print(len(json.load(open(sys.argv[1]))['durees']))" "$V/durees.json" 2>/dev/null || echo 6)   # nombre de plans (6 d'ordinaire)
LAB=""
for N in $(seq 1 "$NP"); do
  F="$V/out/p$N/p${N}_final.mp4"
  [ -f "$F" ] || { echo "ÉCHEC : $F manquant (lancer produire.sh sur p$N)"; exit 1; }
  D=$(ffprobe -v error -select_streams v:0 -show_entries stream=duration -of csv=p=0 "$F")
  ln -s "$F" "$TMP/p$N.mp4"; echo "file '$TMP/p$N.mp4'" >> "$TMP/liste.txt"   # lien : un chemin avec apostrophe casserait la liste
  ENTREES+=(-i "$F"); FILTRE+="[$N:a]atrim=end=$D,apad=whole_dur=$D,asetpts=PTS-STARTPTS[a$N];"
  ATTENDU=$(python3 -c "print(round($ATTENDU + $D, 4))")
  LAB+="[a$N]"
done
# Image : les 6 flux mis bout à bout sans réencodage (même réglage de rendu pour tous les plans : nombre d'images exact) ;
# son : chaque plan coupé ou complété à la durée exacte de son image, pour que voix et image restent calées sur toute la vidéo.
ffmpeg -y -loglevel error -f concat -safe 0 -i "$TMP/liste.txt" "${ENTREES[@]}" \
  -filter_complex "${FILTRE}${LAB}concat=n=$NP:v=0:a=1[a]" -map 0:v -map '[a]' \
  -c:v copy -c:a pcm_s16le -ar 48000 -ac 2 "$TMP/brut.mkv"
# Conclusion Clark (conclusion/conclusion.mp4, fournie par l'utilisateur, 5 s) collée à la fin, image telle quelle, son ramené
# au même niveau que la vidéo (−14 LUFS, crête −1 dBFS ; souhait de l'utilisateur).
CONCL="$OUT/conclusion/conclusion.mp4"
if [ -f "$CONCL" ]; then
  ATTENDU=$(python3 -c "print(round($ATTENDU + $(ffprobe -v error -select_streams v:0 -show_entries stream=duration -of csv=p=0 "$CONCL") - ${FONDU_CONCLUSION:-0}, 4))")
fi
python3 -I -c "
import os, subprocess, sys; out, brut, sortie, concl = sys.argv[1:5]; sys.path.insert(0, out); from sfx_lib import sonie, VOIX_LUFS
g = VOIX_LUFS - sonie(brut)
fd = float(os.environ.get('FONDU_CONCLUSION', '0'))   # fondu enchaîné (s) du dernier plan vers la conclusion ; 0 = coupe franche
dur = int(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-count_packets', '-show_entries', 'stream=nb_read_packets',
                         '-of', 'csv=p=0', brut], capture_output=True, text=True).stdout) / 30   # durée de l'image (le son peut dépasser)
fin = ['-c:a', 'aac', '-b:a', '192k', '-ac', '2', '-movflags', '+faststart', sortie]
if os.path.exists(concl):   # plans ramenés à −14 LUFS, puis la conclusion à la suite (image réencodée une fois, crf 18)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', brut, '-i', concl, '-filter_complex',
                    f'[0:a]volume={g:.2f}dB,alimiter=limit=0.84:level=false,aresample=48000[a0];'
                    f'[1:a]volume={VOIX_LUFS - sonie(concl):.2f}dB,alimiter=limit=0.84:level=false,aresample=48000,aformat=channel_layouts=stereo[a1];[0:v]setsar=1,fps=30,format=yuv420p,settb=AVTB[v0];'
                    '[1:v]scale=1080:1920,fps=30,setsar=1,format=yuv420p,settb=AVTB[v1];' + (
                    f'[v0][v1]xfade=transition=fade:duration={fd}:offset={dur - fd:.4f}[v];[a0][a1]acrossfade=d={fd}[a]' if fd > 0 else
                    '[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]'),
                    '-map', '[v]', '-map', '[a]', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p'] + fin, check=True)
else:
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', brut, '-af', f'volume={g:.2f}dB,alimiter=limit=0.84:level=false', '-c:v', 'copy'] + fin, check=True)
print(f'→ {sortie} (plans bout à bout, voix off incluse, gain {g:+.2f} dB' + (', conclusion Clark à la fin)' if os.path.exists(concl) else ')'))" "$OUT" "$TMP/brut.mkv" "$S" "$CONCL"
AVEC_VOIX=1 "$OUT/verifier.sh" "$S" "$ATTENDU"
# Fluidité de bout en bout : conduite du rideau (durées) et les 5 coupes (aucun saut d'image). Un ÉCHEC se corrige avant la livraison.
python3 -I "$OUT/fluidite.py" "$V" || echo "ÉCHEC fluidité : corriger le plan (ou la conduite) signalé, relancer produire.sh puis assembler.sh"
