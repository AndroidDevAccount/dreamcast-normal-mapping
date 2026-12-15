#!/bin/bash
set -euo pipefail
cd /project/sector9
edition=${1:-r5-controls}
case "$edition" in
    r5-controls)
        version=V0.505
        release_date=20261215
        title='SECTOR9 LAB CONTROLS'
        test_image=build/sector9-hardware-lab-r5-controls-test.cdi
        ;;
    r5)
        version=V0.500
        release_date=20261212
        title='SECTOR9 HARDWARE LAB'
        test_image=build/sector9-hardware-lab-test.cdi
        ;;
    *) echo "Unknown hardware lab edition: $edition" >&2; exit 2 ;;
esac
out="dist/hardware-lab-$edition"
mkdir -p "$out"
make -j2 build/sector9-hardware-lab.elf build/sector9-hardware-lab-test.elf
tool=/toolchain/tools/mkdcdisc-build/mkdcdisc
if [[ "$edition" == r5 ]]; then
    make build/sector9-lava-test.elf
    "$tool" -e build/sector9-lava-test.elf -D build/cdroot -o build/sector9-lava-test.cdi -n 'SECTOR9 LAVA TEST' -a 'SECTOR 9 TEAM' -r "$release_date" -N --duplicates-once --allow-overwrite
fi
cp build/sector9-hardware-lab.elf "$out/sector9-hardware-lab.elf"
"$tool" -e build/sector9-hardware-lab-test.elf -D build/cdroot -o "$test_image" -n 'SECTOR9 HARDWARE TEST' -a 'SECTOR 9 TEAM' -r "$release_date" -N --duplicates-once --allow-overwrite
"$tool" -e "$out/sector9-hardware-lab.elf" -D build/cdroot -o "$out/sector9-hardware-lab-$edition.cdi" -n "$title" -a 'SECTOR 9 TEAM' -r "$release_date" -P "$version" --duplicates-once --allow-overwrite
