#!/bin/bash
set -euo pipefail
cd /project/sector9
tool=/toolchain/tools/mkdcdisc-build/mkdcdisc
out=dist/hardware-lab-r5-small-pores
mkdir -p "$out"
cp dist/hardware-lab-r5/sector9-hardware-lab.elf "$out/sector9-hardware-lab.elf"
"$tool" -e build/sector9-lava-test.elf -D build/cdroot -o build/sector9-lava-small-pores-test.cdi -n 'SECTOR9 FINER BASALT TEST' -a 'SECTOR 9 TEAM' -r 20261212 -N --duplicates-once --allow-overwrite
"$tool" -e "$out/sector9-hardware-lab.elf" -D build/cdroot -o "$out/sector9-hardware-lab-r5-small-pores.cdi" -n 'SECTOR9 FINER BASALT' -a 'SECTOR 9 TEAM' -r 20261212 -P V0.501 --duplicates-once --allow-overwrite
