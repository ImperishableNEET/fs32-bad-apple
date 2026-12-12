"""Build a local FS32 shadow-video cartridge from a video file, or a calibration clip."""
import argparse
from html import escape
from pathlib import Path
import struct
import subprocess
import sys
import zlib

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
SDK = HERE.parent / 'public-build' / 'field-station-32' / 'machine'
sys.path.insert(0, str(SDK))
from build_cart import HEADER, build_firmware
from build_portable import build
from guest import BLANK_BUDGET, FRAME_OVERHEAD, INSTRUCTIONS_PER_SPAN, firmware as guest_firmware

W, H, FPS, SAMPLE_RATE = 320, 200, 24, 16000


def encode(frame, previous, guest=False):
    changed = np.ones((H, W), dtype=bool) if previous is None else frame != previous
    # Split dirty runs both at clean pixels and at ink transitions.
    same = frame[:, 1:] == frame[:, :-1]
    joined = changed[:, 1:] & changed[:, :-1] & same
    starts = changed.copy()
    ends = changed.copy()
    starts[:, 1:] &= ~joined
    ends[:, :-1] &= ~joined
    y, x = np.nonzero(starts)
    if not guest and len(x) * 4 >= W * H // 8:
        return b'\x01' + np.packbits(frame).tobytes()
    _, last = np.nonzero(ends)
    words = x | (y << 9) | ((last - x) << 17) | (frame[y, x].astype('uint32') << 26)
    words = words.astype('<u4').tobytes()
    return words if guest else b'\x00' + words


def movie_frames(path, width, height, fps, rgb=False):
    scanout_height = height * 6 // 5
    filters = (f'fps={fps},scale={width}:{scanout_height}:force_original_aspect_ratio=decrease,'
               f'pad={width}:{scanout_height}:(ow-iw)/2:(oh-ih)/2,scale={width}:{height}')
    pixel_format = 'rgb24' if rgb else 'gray'
    command = ['ffmpeg', '-v', 'error', '-i', str(path), '-map', '0:v:0',
               '-vf', filters, '-f', 'rawvideo', '-pix_fmt', pixel_format, '-']
    with subprocess.Popen(command, stdout=subprocess.PIPE) as process:
        while raw := process.stdout.read(width * height * (3 if rgb else 1)):
            pixels = np.frombuffer(raw, np.uint8)
            yield pixels.reshape(height, width, 3) if rgb else pixels.reshape(height, width) >= 128
        if process.wait():
            raise ValueError('Video decode failed')


def calibration():
    y, x = np.ogrid[:H, :W]
    for i in range(48):
        yield ((x - 36 - i * 5) ** 2 + ((y - 100) * 1.2) ** 2 < 28 ** 2)


def credits(calibration_only, custom_lines=None):
    frame = Image.new('1', (W, H))
    draw = ImageDraw.Draw(frame)
    font = ImageFont.load_default()
    lines = ['Bad Apple!! feat. nomico', 'Original music: ZUN',
             'Arrangement: Masayoshi Minoshima', 'Alstroemeria Records',
             'Lyrics: Haruka   /   Vocals: nomico', 'Shadow animation: Anira',
             'FS32 port by Imperishable_NEET and Codex',
             'Brought to you by Imperishable_NEET']
    if custom_lines is not None:
        lines = custom_lines
    if calibration_only:
        lines.insert(0, 'FS32 calibration clip / intended feature credits')
    for i, line in enumerate(lines):
        draw.text((W // 2, 22 + i * 18), line, fill=1, font=font, anchor='mt')
    return np.asarray(frame)


def audio(path, sample_rate):
    # An optional audio stream can be absent from silent video sources.
    probe = subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'a:0',
                                     '-show_entries', 'stream=index', '-of', 'csv=p=0', str(path)])
    if not probe.strip():
        return b''
    return subprocess.check_output(['ffmpeg', '-v', 'error', '-i', str(path), '-map', '0:a:0',
                                    '-ac', '1', '-ar', str(sample_rate), '-f', 's8', '-'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--video', type=Path)
    source.add_argument('--calibration', action='store_true')
    parser.add_argument('--out', type=Path, required=True, help='Output filename stem')
    parser.add_argument('--compact', action='store_true', help='160 × 100 video at 12 Hz with 8 kHz audio')
    parser.add_argument('--color', action='store_true', help='Compact 80 × 50 video with 16 colors')
    parser.add_argument('--guest', action='store_true', help='Decode spans on the guest CPU at 30 Hz')
    parser.add_argument('--title', help='Custom title for imported media')
    parser.add_argument('--credit', action='append', help='End-card line, repeat for additional lines')
    args = parser.parse_args()
    if args.calibration and (args.compact or args.color or args.title or args.credit):
        parser.error('Custom timing, title and credits require --video')
    if args.color:
        args.compact = True
    if args.guest and args.compact:
        parser.error('Choose either --guest or --compact')
    width, height, fps, sample_rate = (160, 100, 12, 8000) if args.compact else (W, H, FPS, SAMPLE_RATE)
    if args.color:
        width, height = 80, 50
        samples = list(movie_frames(args.video, width, height, '1/4', rgb=True))
        # Index 0 is black and 1 is white for the full-resolution credit frame.
        colors = Image.fromarray(np.vstack(samples)).quantize(colors=14).getpalette()[:42]
        palette = Image.new('P', (1, 1))
        palette.putpalette([0, 0, 0, 255, 255, 255] + colors + [0] * (768 - 48))
    if args.guest and args.video:
        fps = 30
    title = args.title or ('FS32 calibration' if args.calibration else 'Bad Apple!!')
    credit_lines = args.credit or ([title, 'FS32 port by Imperishable_NEET and Codex'] if args.title else None)
    previous = None if args.guest else np.zeros((H, W), dtype=bool)
    stream = bytearray()
    offsets = []
    for frame in movie_frames(args.video, width, height, fps, args.color) if args.video else calibration():
        offsets.append(len(stream))
        if args.color:
            indices = np.asarray(Image.fromarray(frame).quantize(palette=palette, dither=Image.Dither.NONE)).ravel()
            indices = np.where(indices < 16, indices, 0)
            stream.extend(b'\x03' + ((indices[::2] << 4) | indices[1::2]).astype(np.uint8).tobytes())
        elif args.compact:
            stream.extend(b'\x02' + np.packbits(frame).tobytes())
        else:
            stream.extend(encode(frame, previous, args.guest))
            previous = frame
    if not offsets:
        parser.error('Empty video')
    count = len(offsets)
    offsets.append(len(stream))
    end_card = credits(args.calibration, credit_lines)
    # A full-resolution keyframe clears the compact movie and keeps the lettering sharp.
    stream.extend(b'\x01' + np.packbits(end_card).tobytes() if args.compact else encode(end_card, previous, args.guest))
    offsets.append(len(stream))
    files = {name: (HERE / name).read_bytes() for name in ['index.html', 'player.js']}
    if args.color:
        files['palette.rgb'] = bytes(palette.getpalette())
    if args.title:
        files['index.html'] = files['index.html'].decode().replace(
            'FS32 • Bad Apple!!</title>', f'FS32 • {escape(title)}</title>').encode()
    files.update({'indexed.sdk': b'1', 'frames.bin': stream,
                  'directory.bin': np.asarray(offsets, dtype='<u4').tobytes(),
                  'sound.s8': audio(args.video, sample_rate) if args.video else b'',
                  'timing.bin': struct.pack('<II', fps, sample_rate), 'title.txt': title.encode()})
    if args.guest:
        peak = max(INSTRUCTIONS_PER_SPAN * (b-a)//4 + FRAME_OVERHEAD for a, b in zip(offsets, offsets[1:]))
        if peak > BLANK_BUDGET:
            parser.error(f'Frame needs up to {peak:,} guest instructions and exceeds one blank')
        files['guest-video.sdk'] = b'1'
        print(f'Guest instruction upper bound: {peak:,} per frame')
    firmware = guest_firmware() if args.guest else build_firmware()
    cart = bytearray(HEADER.pack(b'FC32', 1, len(firmware), 0, 0, len(files))) + firmware
    for name, data in files.items():
        cart.extend(struct.pack('<HI', len(name), len(data)) + name.encode() + data)
    cart.extend(struct.pack('<I', zlib.crc32(cart)))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.with_suffix('.fc32').write_bytes(cart)
    build(args.out.with_suffix('.html'), cart)
    print(f'{count} frames at {fps} Hz; {len(stream):,} video bytes; {len(files["sound.s8"]):,} PCM bytes')


if __name__ == '__main__':
    main()
