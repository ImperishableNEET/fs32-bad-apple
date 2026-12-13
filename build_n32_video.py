"""Port the public 24 fps monochrome FS32 calibration FC32 to production N32."""

import argparse
import os
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import zlib


HERE = Path(__file__).resolve().parent
NATIVE_ASSETS = """\
    .section .rodata.calibration,"a",@progbits
    .balign 4
    .globl calibration_offsets
calibration_offsets:
    .incbin "offsets.bin"
    .globl calibration_spans
calibration_spans:
    .incbin "spans.bin"
"""


def calibration_packets(source):
    data = source.read_bytes()
    header = struct.Struct("<4s5I")
    if len(data) < header.size + 4:
        raise ValueError("Calibration FC32 is truncated")
    magic, version, firmware, code_entry, save_bytes, count = header.unpack_from(data)
    payload = data[:-4]
    if ((magic, version, code_entry, save_bytes) != (b"FC32", 1, 0, 0)
            or zlib.crc32(payload) != struct.unpack_from("<I", data, len(payload))[0]):
        raise ValueError("Invalid calibration FC32 header or CRC")

    files = {}
    cursor = header.size + firmware
    for _ in range(count):
        name_size, file_size = struct.unpack_from("<HI", payload, cursor)
        cursor += 6
        end = cursor + name_size + file_size
        if end > len(payload):
            raise ValueError("Calibration FC32 file table is truncated")
        name = payload[cursor:cursor + name_size]
        if name in files:
            raise ValueError("Duplicate file in calibration FC32")
        files[name] = payload[cursor + name_size:end]
        cursor = end
    if cursor != len(payload):
        raise ValueError("Invalid calibration FC32 file table length")
    if (files.get(b"guest-video.sdk") != b"1" or files.get(b"sound.s8") != b""
            or files.get(b"title.txt") != b"FS32 calibration"
            or files.get(b"timing.bin") != struct.pack("<II", 24, 16000)):
        raise ValueError("Use the public silent 24 fps monochrome guest calibration FC32")

    spans = files[b"frames.bin"]
    offsets = struct.unpack("<50I", files[b"directory.bin"])
    if (offsets[0] != 0 or offsets[-1] != len(spans)
            or any(offset % 4 for offset in offsets)
            or any(a > b for a, b in zip(offsets, offsets[1:]))):
        raise ValueError("Invalid calibration packet offsets")
    for (word,) in struct.iter_unpack("<I", spans):
        x, y, length = word & 511, (word >> 9) & 255, ((word >> 17) & 511) + 1
        if x + length > 320 or y >= 200 or word >> 26 > 1:
            raise ValueError("Calibration span outside the monochrome display")
    return struct.pack("<50I", *(offset // 4 for offset in offsets)), spans


def build(args):
    machine = args.station.resolve() / "machine"
    sys.path.insert(0, str(machine))
    from build_n32 import pack_cartridge
    from build_portable import build as build_portable

    zig = Path(args.zig).resolve() if Path(args.zig).is_file() else args.zig
    if subprocess.check_output([zig, "version"], text=True).strip() != "0.13.0":
        raise ValueError("N32 requires Zig 0.13.0")
    sdk = machine / "n32"
    offsets, spans = calibration_packets(args.fixture)
    flags = [
        "-target", "mipsel-freestanding-none", "-mcpu=mips1+soft_float+noabicalls",
        "-mabi=32", "-msoft-float", "-mno-abicalls", "-G0", "-fno-pic", "-fno-pie",
        "-ffreestanding", "-fno-stack-protector", "-mno-check-zero-division",
        "-Os", "-Wall", "-Wextra", "-I", sdk,
    ]
    with TemporaryDirectory(prefix="n32-calibration-") as temporary:
        scratch = Path(temporary)
        (scratch / "offsets.bin").write_bytes(offsets)
        (scratch / "spans.bin").write_bytes(spans)
        (scratch / "calibration.S").write_text(NATIVE_ASSETS, encoding="ascii")
        objects = []
        for source in (sdk / "crt0.S", HERE / "n32_video.c", scratch / "calibration.S"):
            obj = scratch / source.with_suffix(".o").name
            subprocess.run([zig, "cc", *flags, "-c", source, "-o", obj], cwd=scratch, check=True)
            objects.append(obj)
        elf = scratch / "calibration.elf"
        subprocess.run([zig, "ld.lld", "-m", "elf32ltsmip", "-T", sdk / "cartridge.ld",
                        *objects, "-o", elf], cwd=scratch, check=True)
        image, instructions = pack_cartridge(elf.read_bytes())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    cart = args.out.with_suffix(".n32")
    cart.write_bytes(image)
    build_portable(args.out.with_suffix(".html"), image)
    print(f"{cart}: {len(image):,} bytes, {instructions:,} MIPS I instruction words, "
          f"{len(spans):,} bytes of original ROM packets")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, default=HERE / "FS32 Calibration.fc32",
                        help="public monochrome guest calibration release cartridge")
    parser.add_argument("--station", type=Path, default=HERE.parent / "field-station-32",
                        help="production N32 station checkout")
    parser.add_argument("--zig", default=os.environ.get("ZIG", "zig"))
    parser.add_argument("--out", type=Path, default=HERE / "n32-local/FS32-Calibration",
                        help="output path stem")
    args = parser.parse_args()
    try:
        build(args)
    except (OSError, ValueError, subprocess.CalledProcessError, struct.error, KeyError) as error:
        parser.exit(1, f"N32 calibration build failed: {error}\n")


if __name__ == "__main__":
    main()
