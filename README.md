# Bad Apple!! for Field Station 32

The release contains the player, encoder, and an original calibration clip. Supply your own copy of the song and animation to build the full cartridge locally.

To rebuild from another copy, drop a local copy of the shadow-animation music video onto **Import Bad Apple.cmd**. It creates **private/FS32 Bad Apple.fc32** for a stock Field Station and opens **private/FS32 Bad Apple.html**, a self-contained copy of the emulator with the cartridge mounted. Click Play to start with sound. Pause, Resume and Replay operate inside the cartridge. A silent source produces a silent cartridge.

**FS32 Calibration.html** contains an original two-second moving target to exercise the player. It ends with a calibration-labeled version of the feature credit card.

The encoder requires Python 3 with NumPy and Pillow, ffmpeg and ffprobe on PATH, and the [Field Station 32 SDK](https://github.com/ImperishableNEET/field-station-32) at `../public-build/field-station-32` relative to this repository. Playback is offline.

```powershell
python build.py --guest --video "C:\media\Bad Apple.mp4" --out "private\FS32 Bad Apple"
python build.py --guest --calibration --out "FS32 Calibration"
python test_player.py "FS32 Calibration.html"
```

![The opening apple shot playing on Field Station 32, with the playback controls visible](screenshots/bad-apple-guest-playback.png)

*The opening apple shot on the FS32 guest CPU. Shadow animation by Anira.*

## Reference input checksum

The guest CPU benchmark used a 480 × 360, 30 fps MP4 of the `sm8628149` shadow animation with audio. The exact input was 22,099,168 bytes.

SHA-256 `faf50034a3f0a9bf5f4180e720ecf6aea6b21f0b64972b0104898662dec7442d`

The checksum identifies those exact MP4 bytes. A remux or re-encode can have a different checksum, and the player accepts other local copies. On Windows, compare your file with `Get-FileHash -Algorithm SHA256 -LiteralPath 'Bad Apple.mp4'`.

## Cartridge format

Guest mode plays video at 30 fps. Each frame packet stores changed horizontal runs as little-endian 32-bit words holding x, y, width minus one, and ink. Browser code copies each packet verbatim to RAM. The guest CPU unpacks it and writes the existing span registers. The display expands the resident 320 × 200 indexed sheet to 320 × 240. A single signed 8-bit mono PCM voice at 16 kHz paces video playback. The credit frame stays on screen until replay.

The guest budget is 100,000 instructions per 60 Hz vertical blank. The full Bad Apple test ran all 6,573 frames plus the credit frame, one packet per blank at most. The measured peak was 31,465 and the mean was 6,428 guest instructions per packet. The count includes guest dispatch and display writes. Browser transport and audio mixing run on the host.

Omit `--guest` to use the browser decoder. Its `--compact` mode stores 160 × 100 one-bit frames at 12 fps. `--color` stores 80 × 50 frames with a 16-color palette. Both use signed 8 kHz mono PCM. Use `--title` and repeated `--credit` options for custom imports.

`--showcase` uses the full 320 × 200 indexed sheet, a palette of up to 256 colors per picture, and two signed 8-bit PCM channels at 44.1 kHz. It runs at 25 fps by default. Use `--fps` to match the source cadence and `--grayscale` to retain all 256 levels in a monochrome film. The host inflates the packed frames and hands the indices and palette to the FS32 scanout device. The guest CPU benchmark uses `--guest`.

## Calibration downloads

Each mode is available as an offline HTML player and as an FC32 cartridge. The compact tests are silent. The indexed stereo test alternates tones between the left and right channels.

| Mode | Offline HTML | FC32 |
| --- | --- | --- |
| Guest CPU, 1-bit | [Player](https://github.com/ImperishableNEET/fs32-bad-apple/releases/download/v0.1.0/FS32-Calibration.html) | [Cart](https://github.com/ImperishableNEET/fs32-bad-apple/releases/download/v0.1.0/FS32-Calibration.fc32) |
| Compact 1-bit | [Player](https://github.com/ImperishableNEET/fs32-bad-apple/releases/download/v0.1.0/FS32-Calibration-1bit.html) | [Cart](https://github.com/ImperishableNEET/fs32-bad-apple/releases/download/v0.1.0/FS32-Calibration-1bit.fc32) |
| Compact 16-color | [Player](https://github.com/ImperishableNEET/fs32-bad-apple/releases/download/v0.1.0/FS32-Calibration-16color.html) | [Cart](https://github.com/ImperishableNEET/fs32-bad-apple/releases/download/v0.1.0/FS32-Calibration-16color.fc32) |
| Full indexed stereo | [Player](https://github.com/ImperishableNEET/fs32-bad-apple/releases/download/v0.1.0/FS32-Calibration-Showcase.html) | [Cart](https://github.com/ImperishableNEET/fs32-bad-apple/releases/download/v0.1.0/FS32-Calibration-Showcase.fc32) |
| Grand Prismatic Spring, Yellowstone | [Player](https://github.com/ImperishableNEET/fs32-bad-apple/releases/download/v0.1.0/FS32-Grand-Prismatic-Spring.html) | [Cart](https://github.com/ImperishableNEET/fs32-bad-apple/releases/download/v0.1.0/FS32-Grand-Prismatic-Spring.fc32) |

The Yellowstone cartridge uses public-domain footage and field audio by Neal Herbert of the National Park Service. It plays at 30 fps through the full indexed stereo mode. [Original NPS footage and usage information](https://www.nps.gov/media/video/view.htm?id=7E5FFF00-155D-451F-676262A83E6E19C7)

## Original work

Bad Apple!! was composed by ZUN. Alstroemeria Records' vocal arrangement features Masayoshi Minoshima (arrangement), Haruka (lyrics) and nomico (vocals). Anira (あにら) created the shadow animation. See the [label's recording](https://www.youtube.com/watch?v=i41KoE0iMYU), [label credits](https://alst.net/arcd0060/) and [original animation](https://www.nicovideo.jp/watch/sm8628149).

FS32 port by Imperishable_NEET and Codex.

Brought to you by Imperishable_NEET
