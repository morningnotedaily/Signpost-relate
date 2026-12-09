#!/bin/bash
# Assemble the demo video from the recorded session and the title/CLI/end cards.
set -euo pipefail

cd "$(dirname "$0")/.."
VID=video
FONT=/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf
mkdir -p "$VID/caps" "$VID/build"

python3 - <<'PY'
caps = [
    (0.6, 3.4, "One change request. Four years of decisions, incidents and docs behind it."),
    (3.6, 6.2, "Hover a card and the graph draws the path that pulled it in."),
    (6.6, 9.5, "The decision in force: ADR-031, keys derived server-side."),
    (9.8, 12.2, "ADR-014 \u2014 the fix that failed \u2014 is withheld, and named with its successor."),
    (12.5, 19.4, "A keyword search on the same task still returns decisions that are no longer true."),
    (19.8, 23.8, "The pack is a token budget. Tighten it and the weakest paths drop out."),
    (24.1, 26.9, "Loosen it and the same paths return. The order comes from the graph."),
    (27.2, 30.4, "Another task: rotate signing keys without logging anyone out."),
    (30.8, 34.0, "ADR-052 first, then the incident that forced it."),
    (34.4, 39.4, "Backfill the ledger: ADR-045 outranks the deprecated dual-write."),
]
import os
os.makedirs("video/caps", exist_ok=True)
for i, (a, b, text) in enumerate(caps, 1):
    with open(f"video/caps/{i:02d}.txt", "w", encoding="utf-8") as fh:
        fh.write(text)
    with open(f"video/caps/{i:02d}.time", "w") as fh:
        fh.write(f"{a} {b}\n")
print("captions written:", len(caps))
PY

# 1. title card -----------------------------------------------------------
ffmpeg -y -loglevel error -loop 1 -i "$VID/intro.png" -t 4 \
  -vf "fade=t=in:st=0:d=0.6,fade=t=out:st=3.3:d=0.7,format=yuv420p" \
  -r 25 -c:v libx264 -crf 18 "$VID/build/01-intro.mp4"

# 2. the recorded session, with captions ----------------------------------
FILTER="scale=1600:1000,format=yuv420p,drawbox=x=0:y=ih-140:w=iw:h=140:color=0x05070a@0.55:t=fill"
for f in "$VID"/caps/*.txt; do
  n=$(basename "$f" .txt)
  read -r A B < "$VID/caps/$n.time" || true
  FILTER="$FILTER,drawtext=fontfile=$FONT:textfile=$f:fontsize=29:fontcolor=white:box=1:boxcolor=0x05070a@0.85:boxborderw=18:x=(w-text_w)/2:y=h-86:enable='between(t,$A,$B)'"
done
FILTER="$FILTER,fade=t=in:st=0:d=0.4,fade=t=out:st=39.2:d=1.0"
ffmpeg -y -loglevel error -i "$VID/raw/session.webm" -vf "$FILTER" \
  -r 25 -c:v libx264 -crf 18 -an "$VID/build/02-app.mp4"

# 3. CLI card -------------------------------------------------------------
ffmpeg -y -loglevel error -loop 1 -i "$VID/cli.png" -t 8 \
  -vf "fade=t=in:st=0:d=0.5,fade=t=out:st=7.3:d=0.7,format=yuv420p" \
  -r 25 -c:v libx264 -crf 18 "$VID/build/03-cli.mp4"

# 4. end card -------------------------------------------------------------
ffmpeg -y -loglevel error -loop 1 -i "$VID/outro.png" -t 6 \
  -vf "fade=t=in:st=0:d=0.5,fade=t=out:st=5.2:d=0.8,format=yuv420p" \
  -r 25 -c:v libx264 -crf 18 "$VID/build/04-outro.mp4"

# 5. concat ---------------------------------------------------------------
: > "$VID/build/list.txt"
for f in 01-intro 02-app 03-cli 04-outro; do
  echo "file '$f.mp4'" >> "$VID/build/list.txt"
done
ffmpeg -y -loglevel error -f concat -safe 0 -i "$VID/build/list.txt" -c copy \
  -movflags +faststart "$VID/signpost-demo.mp4"

ffprobe -v error -show_entries format=duration,size -of default=nw=1 "$VID/signpost-demo.mp4"
