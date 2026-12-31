#!/bin/bash
# EdgeGuard TinyML QEMU ESP32 simulation runner
# Copyright (c) 2026 Muhammad Talha - EG-MT-2026-001
cd "$(dirname "$0")"
export LD_LIBRARY_PATH="$HOME/workspace/tools/esp32-qemu/libs/usr/lib/x86_64-linux-gnu"
exec "$HOME/workspace/tools/esp32-qemu/qemu/bin/qemu-system-xtensa" \
  -nographic -machine esp32 \
  -drive file=flash_image.bin,if=mtd,format=raw
