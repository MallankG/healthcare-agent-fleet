#!/bin/sh
# Build the playbook and render relay.mp4. The free edge voices sometimes drop a
# line and leave an empty file behind, so clear those and retry.
cd "$(dirname "$0")/../.." || exit 1
python3 demo/relay/build.py
for _ in $(seq 25); do
  find demo/relay/audio -name '*.mp3' -size -2k -delete 2>/dev/null
  out=$(~/.claude/skills/ndemo/ndemo render "$PWD/demo/relay/relay.yaml" 2>&1) && {
    echo "$out"
    cd demo/relay && ffmpeg -v error -y -i relay.mp4 -c:v copy -af loudnorm=I=-16:TP=-1.5 -ar 48000 -b:a 192k .run/loud.mp4 && mv .run/loud.mp4 relay.mp4
    exit
  }
  echo "$out" | grep -q NoAudioReceived || { echo "$out" | tail -30; exit 1; }
  sleep 3
done
echo "voice service kept failing" >&2; exit 1
