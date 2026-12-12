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

## Cartridge format

Guest mode plays video at 30 fps. Each frame packet stores changed horizontal runs as little-endian 32-bit words holding x, y, width minus one, and ink. Browser code copies each packet verbatim to RAM. The guest CPU unpacks it and writes the existing span registers. The display expands the resident 320 × 200 indexed sheet to 320 × 240. A single signed 8-bit mono PCM voice at 16 kHz paces video playback. The credit frame stays on screen until replay.

The guest budget is 100,000 instructions per 60 Hz vertical blank. The full Bad Apple test ran all 6,573 frames plus the credit frame, one packet per blank at most. The measured peak was 31,465 and the mean was 6,428 guest instructions per packet. The count includes guest dispatch and display writes. Browser transport and audio mixing run on the host.

Omit `--guest` to use the browser decoder. Its `--compact` mode stores 160 × 100 one-bit frames at 12 fps. `--color` stores 80 × 50 frames with a 16-color palette. Both use signed 8 kHz mono PCM. Use `--title` and repeated `--credit` options for custom imports.

## Original work

Bad Apple!! was composed by ZUN. Alstroemeria Records' vocal arrangement features Masayoshi Minoshima (arrangement), Haruka (lyrics) and nomico (vocals). Anira (あにら) created the shadow animation. See the [label's recording](https://www.youtube.com/watch?v=i41KoE0iMYU), [label credits](https://alst.net/arcd0060/) and [original animation](https://www.nicovideo.jp/watch/sm8628149).

FS32 port by Imperishable_NEET and Codex.

Brought to you by Imperishable_NEET
