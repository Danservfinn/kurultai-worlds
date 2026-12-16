#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
brain=$(docker build -q --network=none -f fixtures/gen6/Pilotfile fixtures/gen6)
paiza=$(docker build -q --network=none adapters/paiza62)
for image in "$brain" "$paiza"; do
    printf '%s\n' "$image" | grep -Eq '^sha256:[a-f0-9]{64}$'
done
printf '%s' "${brain#sha256:}" > fixtures/gen6/brain.image
printf '%s' "${paiza#sha256:}" > adapters/paiza62/image.id
