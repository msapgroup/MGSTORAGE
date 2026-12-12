set -eu
gcc -c -Os -mabi=ms -mno-red-zone -fno-stack-protector -fshort-wchar -fno-ident -ffreestanding -fno-asynchronous-unwind-tables -fno-merge-constants boot.c
python imports.py >imports.s
as imports.s -o imports.o
as resource.s -o resource.o
ld -mi386pep -s --subsystem windows --entry start --section-start .idata=0x14000e000 --section-start .rsrc=0x14000f000 -o stub.exe boot.o imports.o resource.o
