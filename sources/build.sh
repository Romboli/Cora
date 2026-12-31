#!/bin/sh
# Compile the desktop and web distribution for source-package consumers.
# Run sh sources/build.sh from any directory.
set -eu
cd "$(dirname "$0")/.."
exec make build
