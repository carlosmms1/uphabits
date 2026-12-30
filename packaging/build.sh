#!/bin/bash
# Builds dist/uphabits-<version>-x86_64.AppImage in a container.
set -euo pipefail
cd "$(dirname "$0")/.."
RUN=${CONTAINER:-podman}
mkdir -p dist
$RUN build -q -t uphabits-build packaging
$RUN run --rm --security-opt label=disable -v "$PWD:/src:ro" -v "$PWD/dist:/out" uphabits-build bash /src/packaging/make-appdir.sh
ls -lh dist
