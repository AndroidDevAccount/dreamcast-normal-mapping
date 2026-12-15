#!/bin/bash
set -euo pipefail
cd /project/sector9
make -j4
cp ATTRIBUTIONS.md build/cdroot/CREDITS.TXT
cp /opt/toolchains/dc/kos/doc/LICENSE.md build/cdroot/LICENSE.TXT
tool=/toolchain/tools/mkdcdisc-build/mkdcdisc
"$tool" -e build/sector9-test.elf -D build/cdroot -o build/sector9-test.cdi -n 'SECTOR 9 TEST' -a 'SECTOR 9 TEAM' -r 20261210 -N --duplicates-once --allow-overwrite
"$tool" -e build/sector9-tour.elf -D build/cdroot -o build/sector9-tour.cdi -n 'SECTOR 9 TOUR' -a 'SECTOR 9 TEAM' -r 20261210 -N --duplicates-once --allow-overwrite
"$tool" -e build/sector9-encounter-test.elf -D build/cdroot -o build/sector9-encounter-test.cdi -n 'SECTOR 9 CONTACT TEST' -a 'SECTOR 9 TEAM' -r 20261211 -N --duplicates-once --allow-overwrite
"$tool" -e build/sector9-world-test.elf -D build/cdroot -o build/sector9-world-test.cdi -n 'SECTOR 9 AREAS TEST' -a 'SECTOR 9 TEAM' -r 20261211 -N --duplicates-once --allow-overwrite
if [[ "${1:-}" == release ]]; then
    "$tool" -e build/sector9.elf -D build/cdroot -o dist/sector9-salvage.cdi -n 'SECTOR 9 SALVAGE' -a 'SECTOR 9 TEAM' -r 20261211 -P V0.200 --duplicates-once --allow-overwrite
    cp build/sector9.elf dist/sector9.elf
    cp QUICKSTART.txt dist/QUICKSTART.txt
    cp /opt/toolchains/dc/kos/doc/LICENSE.md dist/KALLISTIOS-LICENSE.md
fi
