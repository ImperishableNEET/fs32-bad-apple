'use strict';
(() => {
  const canvas = document.querySelector('canvas');
  const button = document.querySelector('#play');
  const status = document.querySelector('#status');
  const customPalette = fieldResource('palette.rgb');
  const palette = customPalette || new Uint8Array(768);
  if (!customPalette) palette.fill(255, 3, 6);
  const data = fieldResource('frames.bin');
  const directory = fieldResource('directory.bin');
  const offsets = new DataView(directory.buffer, directory.byteOffset, directory.byteLength);
  const frames = new DataView(data.buffer, data.byteOffset, data.byteLength);
  const last = directory.byteLength / 4 - 2;
  const title = new TextDecoder().decode(fieldResource('title.txt'));
  const sound = fieldResource('sound.s8');
  const rightSound = fieldResource('sound-right.s8');
  const showcase = fieldResource('showcase-video.sdk');
  const timing = fieldResource('timing.bin');
  const timingView = timing && new DataView(timing.buffer, timing.byteOffset, timing.byteLength);
  const fps = timingView ? timingView.getUint32(0, true) : 24;
  const sampleRate = timingView ? timingView.getUint32(4, true) : 16000;
  const guest = fieldResource('guest-video.sdk') && window.parent.fieldStation.cpu;
  let wanted = 0, pending = -1;
  let decoding = false;
  let current = -1;
  let elapsed = 0;
  let started = 0;
  let playing = false;
  let context, buffer, bus, source;
  function clock() { return context ? context.currentTime : performance.now() / 1000; }

  function draw(index) {
    let p = offsets.getUint32(index * 4, true);
    const end = offsets.getUint32((index + 1) * 4, true);
    const format = data[p++];
    if (format === 1 || format === 2 || format === 3) {
      const scale = format === 3 ? 4 : format === 2 ? 2 : 1;
      const width = 320 / scale;
      const inkAt = format === 3
        ? x => (data[p + (x >> 1)] >> (x & 1 ? 0 : 4)) & 15
        : x => (data[p + (x >> 3)] >> (7 - (x & 7))) & 1;
      for (let y = 0; y < 200; y += scale) {
        let left = 0;
        let ink = inkAt(0);
        for (let x = 1; x <= width; x++) {
          const next = x === width ? -1 : inkAt(x);
          if (ink !== next) {
            for (let row = y; row < y + scale; row++)
              fieldIndexedSpan(0, 0, (row << 16) | (left * scale), (x - left) * scale, ink);
            left = x;
            ink = next;
          }
        }
        p += width >> (format === 3 ? 1 : 3);
      }
    } else {
      for (; p < end; p += 4) {
        const word = frames.getUint32(p, true);
        const address = ((word >>> 9 & 255) << 16) | (word & 511);
        fieldIndexedSpan(0, 0, address, (word >>> 17 & 511) + 1, word >>> 26);
      }
    }
  }

  function present(target) {
    if (guest) {
      wanted = target;
      return;
    }
    if (showcase) {
      wanted = target;
      if (!decoding) decodeShowcase();
      return;
    }
    while (current < target) draw(++current);
    fieldIndexedFrame(0, palette, canvas);
    canvas.dataset.frame = current;
  }

  async function decodeShowcase() {
    decoding = true;
    try {
      while (current !== wanted) {
        const index = wanted;
        const start = offsets.getUint32(index * 4, true);
        const end = offsets.getUint32((index + 1) * 4, true);
        const compressed = new Blob([data.subarray(start, end)]);
        const pixels = new Uint8Array(await new Response(
          compressed.stream().pipeThrough(new DecompressionStream('deflate'))
        ).arrayBuffer());
        if (pixels.length !== 768 + 320 * 200) throw Error('Bad indexed video frame');
        fieldIndexedFrame(pixels.subarray(768), pixels.subarray(0, 768), canvas);
        current = index;
        canvas.dataset.frame = index;
      }
    } catch (error) {
      stopAudio();
      playing = false;
      button.disabled = true;
      status.textContent = error.message;
    } finally {
      decoding = false;
    }
  }

  function guestPump() {
    if (pending >= 0 && guest.data.getUint32(0, true) === 0) {
      current = pending;
      pending = -1;
      fieldIndexedFrame(0, palette, canvas);
      canvas.dataset.frame = current;
    }
    if (pending < 0 && current < wanted) {
      pending = current + 1;
      const start = offsets.getUint32(pending * 4, true);
      const end = offsets.getUint32((pending + 1) * 4, true);
      // Transfer the encoded packet verbatim. Only guest opcodes unpack spans.
      guest.ram.set(data.subarray(start, end), 4);
      guest.data.setUint32(0, (end - start) / 4 + 1, true);
    }
    requestAnimationFrame(guestPump);
  }

  function stopAudio() {
    if (source) { source.stop(); source.disconnect(); source = null; }
  }

  function tick() {
    if (!playing) return;
    const target = Math.min(last, Math.floor((elapsed + clock() - started) * fps));
    if (current !== target) present(target);
    if (current === last) {
      playing = false;
      stopAudio();
      button.textContent = 'Replay';
      status.textContent = 'End credits';
    } else requestAnimationFrame(tick);
  }

  async function toggle() {
    if (playing) {
      elapsed += clock() - started;
      playing = false;
      stopAudio();
      button.textContent = 'Resume';
      return;
    }
    if (current === last) {
      current = -1;
      elapsed = 0;
      if (!guest && !showcase)
        for (let y = 0; y < 200; y++) fieldIndexedSpan(0, 0, y << 16, 320, 0);
      present(0);
    }
    if (sound.length) {
      if (!context) {
        context = new AudioContext();
        bus = fieldMixBus(context, context.destination, 'field');
        // One voice per channel keeps the source stereo balance.
        const unit = new FieldPcmVoices(sampleRate);
        unit.start({pcm: fieldDecodePcm(sound, 's8'), sampleRate}, {pan: -1});
        if (rightSound?.length) unit.start({pcm: fieldDecodePcm(rightSound, 's8'), sampleRate}, {pan: 1});
        buffer = context.createBuffer(rightSound?.length ? 2 : 1, sound.length, sampleRate);
        unit.render(buffer.getChannelData(0),
          rightSound?.length ? buffer.getChannelData(1) : new Float32Array(sound.length));
      }
      await context.resume();
      if (elapsed < buffer.duration) {
        source = context.createBufferSource();
        source.buffer = buffer;
        source.connect(bus);
        source.start(0, elapsed);
      }
    }
    status.textContent = title;
    started = clock();
    playing = true;
    button.textContent = 'Pause';
    tick();
  }

  status.textContent = title;
  present(0);
  if (guest) requestAnimationFrame(guestPump);
  button.onclick = async () => {
    button.disabled = true;
    try { await toggle(); }
    catch (error) { status.textContent = error.message; }
    finally { button.disabled = false; }
  };
})();
