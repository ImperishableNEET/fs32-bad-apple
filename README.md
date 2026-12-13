# Bad Apple!! on Field Station 32

Field Station 32 can play the shadow animation in two modes. **1-bit guest mode** runs the frame decoder on the emulated CPU. **Showcase** retains the picture's gray levels and stereo sound for the best playback quality.

| 1-bit guest CPU | Showcase grayscale |
| --- | --- |
| ![Opening apple shot in 1-bit mode](screenshots/bad-apple-guest-playback.png) | ![The same frame in Showcase mode](screenshots/bad-apple-showcase-playback.png) |

*Both captures show frame 291 of the opening apple shot, about 9.7 seconds in. Shadow animation by Anira.*

## Play or build a cartridge

Start with the [public calibration downloads](#calibration-downloads). Open an offline HTML player and click **Play**, or select a `.fc32` file in the [Field Station 32 emulator](https://imperishableneet.github.io/field-station-32/). The full Bad Apple modes below build from a local copy of the music video. The public release contains the player, encoder, original calibration patterns, and public-domain Yellowstone footage.

| Mode | Video | Audio | Frame decoder |
| --- | --- | --- | --- |
| 1-bit guest | 320 × 200, two colors, 30 fps | 16 kHz mono PCM | FS32 guest CPU |
| Showcase | 320 × 200, up to 256 gray levels, 30 fps | 44.1 kHz stereo PCM | Browser-assisted FS32 scanout |

Install Python 3 with NumPy and Pillow, and put ffmpeg and ffprobe on PATH. From this project's checkout, clone the SDK at the path the encoder expects if it isn't already there.

```powershell
python -m pip install numpy Pillow
git clone https://github.com/ImperishableNEET/field-station-32.git ../public-build/field-station-32
```

Drop your local MP4 on **Import Bad Apple.cmd** to build and open the 1-bit version on Windows. To build either version manually, run its command below. Each creates an `.fc32` cartridge and a self-contained `.html` player under `private/`.

```powershell
python build.py --guest --video 'C:\media\Bad Apple.mp4' --out 'private\FS32 Bad Apple Guest'
python build.py --showcase --grayscale --fps 30 --video 'C:\media\Bad Apple.mp4' --out 'private\FS32 Bad Apple Showcase'
```

## Production N32 calibration

The native N32 cartridge plays the original silent 320 × 200 monochrome
calibration at 24 frames per second. The MIPS I C decoder reads the span
packets directly from cartridge ROM and writes the N32 video span registers.
Credits hold for four seconds before playback loops.

Build with Python 3, Zig 0.13.0, and a sibling Field Station 32 checkout
on the `n32/production-spec` branch. Use `--station` and the verifier's
`N32_STATION` environment variable to select a different SDK location.

```sh
python -B build_n32_video.py
node test_n32_calibration.cjs
```

Open `n32-local/FS32-Calibration.html` for offline playback, or mount
`n32-local/FS32-Calibration.n32` in the production station. The verifier
compares all 49 legacy pictures, the 24 fps cadence, credits and replay.
It confirms ROM reads and zero host-link calls. Peak use was 40,587 of
564,480 cycles, with an average of 387 cycles per vblank including holds.
The music video and the color and audio modes use the original FS32 workflow.

## Reference input checksum

The guest benchmark used a 480 × 360, 30 fps MP4 of Anira's `sm8628149` shadow animation with audio. The exact input was 22,099,168 bytes.

SHA-256 `faf50034a3f0a9bf5f4180e720ecf6aea6b21f0b64972b0104898662dec7442d`

Use `Get-FileHash -Algorithm SHA256 -LiteralPath 'Bad Apple.mp4'` to compare the bytes. A remux or re-encode can have a different checksum. The player accepts other source files.

## How playback works

In guest mode, the browser transfers packets of changed horizontal spans to RAM. The guest CPU unpacks them and writes the span registers. The scanout expands the 320 × 200 indexed image to 320 × 240. The 6,573 benchmark frames plus the credit frame ran within the stock budget of 100,000 guest instructions per 60 Hz vertical blank. The measured peak was 31,465 and the mean was 6,428 instructions per packet.

In Showcase mode, the browser inflates independently compressed frames and submits each indexed image and its palette to FS32 scanout. `--fps` matches the source cadence. Omit `--grayscale` to retain color in other material. The encoder also supports `--compact` for 160 × 100 one-bit video at 12 fps, and `--color` for 80 × 50 video with up to 16 colors. The two compact modes use 8 kHz mono audio when the input has audio.

## Calibration downloads

Each mode is available as an offline HTML player and as an FC32 cartridge. The compact tests are silent. The indexed stereo test alternates tones between the left and right channels.

| Mode | Offline HTML | FC32 |
| --- | --- | --- |
| Guest CPU, 1-bit | [Player](https://github.com/ImperishableNEET/fs32-bad-apple/releases/download/v0.1.0/FS32-Calibration.html) | [Cart](https://github.com/ImperishableNEET/fs32-bad-apple/releases/download/v0.1.0/FS32-Calibration.fc32) |
| Compact 1-bit | [Player](https://github.com/ImperishableNEET/fs32-bad-apple/releases/download/v0.1.0/FS32-Calibration-1bit.html) | [Cart](https://github.com/ImperishableNEET/fs32-bad-apple/releases/download/v0.1.0/FS32-Calibration-1bit.fc32) |
| Compact 16-color | [Player](https://github.com/ImperishableNEET/fs32-bad-apple/releases/download/v0.1.0/FS32-Calibration-16color.html) | [Cart](https://github.com/ImperishableNEET/fs32-bad-apple/releases/download/v0.1.0/FS32-Calibration-16color.fc32) |
| Full indexed stereo | [Player](https://github.com/ImperishableNEET/fs32-bad-apple/releases/download/v0.1.0/FS32-Calibration-Showcase.html) | [Cart](https://github.com/ImperishableNEET/fs32-bad-apple/releases/download/v0.1.0/FS32-Calibration-Showcase.fc32) |
| Grand Prismatic Spring, Yellowstone | [Player](https://github.com/ImperishableNEET/fs32-bad-apple/releases/download/v0.1.0/FS32-Grand-Prismatic-Spring.html) | [Cart](https://github.com/ImperishableNEET/fs32-bad-apple/releases/download/v0.1.0/FS32-Grand-Prismatic-Spring.fc32) |

### Color showcase · Grand Prismatic Spring

[![Muted preview of Grand Prismatic Spring captured from FS32 playback](screenshots/grand-prismatic-showcase-preview.gif)](https://imperishableneet.github.io/field-station-32/color-showcase/showcase.mp4)

[Watch the full MP4 with stereo audio](https://imperishableneet.github.io/field-station-32/color-showcase/showcase.mp4) · [Play online in FS32](https://imperishableneet.github.io/field-station-32/color-showcase/)

The 26-second Yellowstone clip runs at 30 fps on a 320 × 200 indexed image with up to 256 colors per frame. The browser decompresses each frame and sends its palette and pixels to the FS32 scanout. Two signed 8-bit PCM channels carry the 44.1 kHz stereo field audio.

Public-domain footage and field audio by Neal Herbert, National Park Service. [Original NPS footage and usage information](https://www.nps.gov/media/video/view.htm?id=7E5FFF00-155D-451F-676262A83E6E19C7)

## Original work

Bad Apple!! was composed by ZUN. Alstroemeria Records' vocal arrangement features Masayoshi Minoshima (arrangement), Haruka (lyrics) and nomico (vocals). Anira (あにら) created the shadow animation. See the [label's recording](https://www.youtube.com/watch?v=i41KoE0iMYU), [label credits](https://alst.net/arcd0060/) and [original animation](https://www.nicovideo.jp/watch/sm8628149).

The music and shadow animation retain their respective rights. Alstroemeria Records requires permission for use of its recording in games and programs. [Music use and licensing](https://alst.net/licensing/)

FS32 port by Imperishable_NEET and Codex.

Brought to you by Imperishable_NEET
