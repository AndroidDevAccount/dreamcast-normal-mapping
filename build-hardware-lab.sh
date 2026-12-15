#!/bin/bash
set -euo pipefail
cd /project/sector9
mkdir -p dist/hardware-lab-r4
make -j2 build/sector9-hardware-lab.elf build/sector9-hardware-lab-test.elf
tool=/toolchain/tools/mkdcdisc-build/mkdcdisc
"$tool" -e build/sector9-hardware-lab-test.elf -D build/cdroot -o build/sector9-hardware-lab-test.cdi -n 'SECTOR9 HARDWARE TEST' -a 'SECTOR 9 TEAM' -r 20261212 -N --duplicates-once --allow-overwrite
"$tool" -e build/sector9-hardware-lab.elf -D build/cdroot -o dist/hardware-lab-r4/sector9-hardware-lab-r4.cdi -n 'SECTOR9 HARDWARE LAB' -a 'SECTOR 9 TEAM' -r 20261212 -P V0.400 --duplicates-once --allow-overwrite
cp build/sector9-hardware-lab.elf dist/hardware-lab-r4/
