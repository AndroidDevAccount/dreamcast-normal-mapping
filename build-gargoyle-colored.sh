#!/bin/bash
set -euo pipefail
cd /project/sector9
tool=/toolchain/tools/mkdcdisc-build/mkdcdisc
out=dist/hardware-lab-r5-colored
mkdir -p "$out"
cp dist/hardware-lab-r5/sector9-hardware-lab.elf "$out/sector9-hardware-lab.elf"
"$tool" -e build/sector9-lava-test.elf -D build/cdroot -o build/sector9-lava-r5-colored-test.cdi -n 'SECTOR9 FRACTURED BASALT TEST' -a 'SECTOR 9 TEAM' -r 20261212 -N --duplicates-once --allow-overwrite
"$tool" -e "$out/sector9-hardware-lab.elf" -D build/cdroot -o "$out/sector9-hardware-lab-r5-colored.cdi" -n 'SECTOR9 FRACTURED BASALT' -a 'SECTOR 9 TEAM' -r 20261212 -P V0.503 --duplicates-once --allow-overwrite
