#!/usr/bin/env bash
# Builds the two Lambda layers (Python 3.13, x86_64). Run from the project root.
set -euo pipefail
for package in pillow pypdfium2; do
  work=$(mktemp -d)
  pip download "$package" --only-binary=:all: --python-version 3.13 \
    --platform manylinux2014_x86_64 --platform manylinux_2_17_x86_64 \
    --platform manylinux_2_27_x86_64 --platform manylinux_2_28_x86_64 -d "$work/wheels"
  mkdir "$work/python"
  unzip -q "$work"/wheels/*.whl -d "$work/python"
  out="$PWD/$package-layer.zip"
  (cd "$work" && zip -qr9 "$out" python)
  echo "Built $out"
done
