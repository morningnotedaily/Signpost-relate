#!/bin/bash
# Assemble the demo video from the recorded session and the title/CLI/end cards.
set -euo pipefail

cd "$(dirname "$0")/.."
VID=video
FONT=/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf
mkdir -p "$VID/caps" "$VID/build"

python3 - <<'PY'
import json, os

marks = json.load(open("video/marks.json"))
t = {label: value for value, label in marks}

def win(a, b, pad_a=0.25, pad_b=0.3):
    return (max(0.3, t[a] + pad_a), t[b] - pad_b)

captions = [
    (0.6, t["hover"] - 0.2, "One change request. Four years of decisions, incidents and docs behind it."),
    (t["hover"] + 0.3, t["decision"] - 0.2, "Hover a card and the graph draws the path that pulled it in."),
    (t["decision"] + 0.3, t["compare"] - 0.5, "The decision in force: ADR-031 \u2014 and ADR-014, which it replaced, is withheld."),
    (t["compare"] + 0.9, t["compare-closed"] - 0.3, "A keyword search on the same task still returns decisions that are no longer true."),
    (t["compare-closed"] + 0.9, t["restored"] - 0.7, "The pack is a token budget. Tighten it and the weakest paths drop out."),
    (t["restored"] - 0.6, t["task105"] - 0.3, "Loosen it and the same paths return. The order comes from the graph."),
    (t["task105"] + 0.3, t["adr052"] - 0.3, "Another task, same engine: rotate signing keys without logging anyone out."),
    (t["adr052"] + 0.3, t["task106"] - 0.3, "ADR-052 first, then the incident that forced it."),
    (t["task106"] + 0.3, t["end"] - 0.3, "Backfill the ledger: ADR-045 outranks the deprecated dual-write."),
]

OFF = 1.15  # the video starts a moment before the page finishes loading
captions = [(max(0.35, a - OFF), b - OFF) + (txt,) for a, b, txt in captions]

os.makedirs("video/caps", exist_ok=True)
for i, (a, b, text) in enumerate(captions, 1):
    with open(f"video/caps/{i:02d}.txt", "w", encoding="utf-8") as fh:
        fh.write(text)
    with open(f"video/caps/{i:02d}.time", "w") as fh:
        fh.write(f"{a:.2f} {b:.2f}\n")
    print(f"caption {i}: {a:.1f}-{b:.1f}  {text[:40]}")
PY

# 1. title card -----------------------------------------------------------
ffmpeg -y -loglevel error -loop 1 -i "$VID/intro.png" -t 5 \
  -vf "fade=t=in:st=0:d=0.6,fade=t=out:st=4.3:d=0.7,format=yuv420p" \
  -r 25 -c:v libx264 -crf 18 "$VID/build/01-intro.mp4"

# 2. the recorded session, with captions ----------------------------------
FILTER="setpts=PTS-STARTPTS,scale=1600:1000,format=yuv420p,drawbox=x=0:y=ih-140:w=iw:h=140:color=0x05070a@0.55:t=fill"
for f in "$VID"/caps/*.txt; do
  n=$(basename "$f" .txt)
  read -r A B < "$VID/caps/$n.time" || true
  FILTER="$FILTER,drawtext=fontfile=$FONT:textfile=$f:fontsize=29:fontcolor=white:box=1:boxcolor=0x05070a@0.85:boxborderw=18:x=(w-text_w)/2:y=h-86:enable='between(t,$A,$B)'"
done
FILTER="$FILTER,fade=t=in:st=0:d=0.4,fade=t=out:st=38.2:d=1.0"
ffmpeg -y -loglevel error -i "$VID/raw/session.webm" -ss 1.15 -vf "$FILTER" \
  -r 25 -c:v libx264 -crf 18 -an "$VID/build/02-app.mp4"

# 3. how-it-decides card --------------------------------------------------
ffmpeg -y -loglevel error -loop 1 -i "$VID/model.png" -t 10 \
  -vf "fade=t=in:st=0:d=0.5,fade=t=out:st=9.3:d=0.7,format=yuv420p" \
  -r 25 -c:v libx264 -crf 18 "$VID/build/03-model.mp4"

# 4. CLI card -------------------------------------------------------------
ffmpeg -y -loglevel error -loop 1 -i "$VID/cli.png" -t 8 \
  -vf "fade=t=in:st=0:d=0.5,fade=t=out:st=7.3:d=0.7,format=yuv420p" \
  -r 25 -c:v libx264 -crf 18 "$VID/build/04-cli.mp4"

# 5. end card -------------------------------------------------------------
ffmpeg -y -loglevel error -loop 1 -i "$VID/outro.png" -t 8 \
  -vf "fade=t=in:st=0:d=0.5,fade=t=out:st=7.2:d=0.8,format=yuv420p" \
  -r 25 -c:v libx264 -crf 18 "$VID/build/05-outro.mp4"

# 6. concat ---------------------------------------------------------------
: > "$VID/build/list.txt"
for f in 01-intro 02-app 03-model 04-cli 05-outro; do
  echo "file '$f.mp4'" >> "$VID/build/list.txt"
done
ffmpeg -y -loglevel error -f concat -safe 0 -i "$VID/build/list.txt" -c copy \
  -movflags +faststart "$VID/signpost-demo.mp4"

ffprobe -v error -show_entries format=duration,size -of default=nw=1 "$VID/signpost-demo.mp4"
