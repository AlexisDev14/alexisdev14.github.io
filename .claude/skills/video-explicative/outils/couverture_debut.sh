#!/bin/bash
# Pose l'affiche (couverture) en tête de la vidéo finale, affichée d'emblée pendant N images (8 ≈ ¼ s, demande d'Alexis du
# 18/12/2026), puis coupe franche vers le début de la vidéo. Son : silence sur la couverture. À lancer sur la version sous-titrée.
#   bash couverture_debut.sh <video.mp4> <affiche.png> <sortie.mp4> [N=8]
set -eo pipefail
V=$1; A=$2; S=$3; N=${4:-8}
ffmpeg -v error -y -loop 1 -framerate 30 -i "$A" -i "$V" -f lavfi -i anullsrc=r=48000:cl=stereo -filter_complex \
  "[0:v]scale=1080:1920,setsar=1,format=yuv420p,trim=end_frame=$N,setpts=PTS-STARTPTS[c];[2:a]atrim=end=$(python3 -c "print($N/30)"),asetpts=PTS-STARTPTS[s];\
[1:v]setsar=1,format=yuv420p[v];[1:a]aresample=48000,aformat=channel_layouts=stereo[a];[c][s][v][a]concat=n=2:v=1:a=1[ov][oa]" \
  -map '[ov]' -map '[oa]' -c:v libx264 -crf 17 -preset medium -pix_fmt yuv420p -r 30 -c:a aac -b:a 192k -movflags +faststart "$S"
echo "→ $S (couverture $N images en tête)"
