'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { createHash } = require('node:crypto');
const sdk = path.resolve(process.env.N32_STATION || path.join(__dirname, '../field-station-32'), 'machine');
const { N32Machine, N32_FRAME_CYCLES } = require(path.join(sdk, 'n32-machine.js'));
const { N32Video } = require(path.join(sdk, 'n32-video.js'));
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const fixture = fs.readFileSync(path.join(__dirname, 'FS32 Calibration.fc32'));
assert.equal(sha(fixture), 'e3e4c612dd11ab4359dc0c19a6184a7ea957eb8bb52b166eb6e16dce9260d32a');
const resources = new Map();
let cursor = 24;
for (const offset of [8, 12, 16]) cursor += fixture.readUInt32LE(offset);
for (let i = 0; i < fixture.readUInt32LE(20); i++) {
  const nameSize = fixture.readUInt16LE(cursor);
  const size = fixture.readUInt32LE(cursor + 2);
  cursor += 6;
  const name = fixture.toString('utf8', cursor, cursor + nameSize);
  cursor += nameSize;
  resources.set(name, fixture.subarray(cursor, cursor + size));
  cursor += size;
}
assert.equal(cursor + 4, fixture.length); // FC32 ends with a four-byte CRC.
assert.equal(resources.get('guest-video.sdk').toString(), '1');
const fps = resources.get('timing.bin').readUInt32LE();
const directory = resources.get('directory.bin');
const packets = resources.get('frames.bin');
const frames = [];
const pixels = Buffer.alloc(320 * 200);
const rgba = Buffer.alloc(320 * 240 * 4, 255);
for (let entry = 0; entry + 4 < directory.length; entry += 4) {
  const start = directory.readUInt32LE(entry);
  const end = directory.readUInt32LE(entry + 4);
  for (let at = start; at < end; at += 4) {
    const word = packets.readUInt32LE(at);
    const x = word & 511, y = (word >>> 9) & 255;
    const length = ((word >>> 17) & 511) + 1, ink = word >>> 26;
    assert(x + length <= 320 && y < 200 && ink <= 1);
    pixels.fill(ink, y * 320 + x, y * 320 + x + length);
  }
  for (let y = 0; y < 240; y++) {
    const row = Math.floor((y + 0.5) * 200 / 240) * 320;
    for (let x = 0; x < 320; x++) {
      const i = (y * 320 + x) * 4;
      rgba.fill(pixels[row + x] * 255, i, i + 3);
    }
  }
  frames.push({ indexHash: sha(pixels), rgbaHash: sha(rgba), start, end });
}
assert.equal(frames.length, 49);
assert.equal(fps, 24);
const cart = fs.readFileSync(process.argv[2] || path.join(__dirname, 'n32-local/FS32-Calibration.n32'));
assert.equal(cart.readUInt32LE(20), 0);
const packetOffset = cart.indexOf(packets);
assert(packetOffset >= 32 && packetOffset % 4 === 0, 'Cart must contain the original aligned packet stream');
assert.equal(cart.indexOf(packets, packetOffset + 1), -1);
const packetAddress = 0x08000000 + packetOffset;
const context = {
  createImageData: (w, h) => ({ data: new Uint8ClampedArray(w * h * 4) }),
  putImageData() {}
};
const canvas = { hidden: true, hasAttribute: () => false, getContext: () => context,
  ownerDocument: { createElement: () => ({ getContext: () => context }) } };
const devices = new N32Video(canvas);
const machine = new N32Machine({ monitor: fs.readFileSync(path.join(sdk, 'monitor.rom')),
  cart, devices, onFault: detail => assert.fail(JSON.stringify(detail)) });
assert.equal(N32_FRAME_CYCLES, 564480);
assert.equal(machine.devLink, undefined);
let packetReads = new Set();
for (const method of ['read', 'write', 'writeMaskedWord']) {
  const original = machine[method].bind(machine);
  machine[method] = function(address, ...args) {
    assert(address < 0x1f802000 || address >= 0x1f802010, 'Host-link access via ' + method);
    if (method === 'read' && !args[1]?.fetch && address >= packetAddress &&
        address < packetAddress + packets.length) {
      for (let n = 0; n < args[0]; n++) packetReads.add(address + n - packetAddress);
    }
    return original(address, ...args);
  };
}
const metrics = new Map();
function measure(group, cycles, blank) {
  const data = metrics.get(group) || { count: 0, total: 0, peak: 0, peakBlank: 0 };
  data.count++;
  data.total += cycles;
  if (cycles > data.peak) { data.peak = cycles; data.peakBlank = blank; }
  metrics.set(group, data);
}
const bootBlanks = 72;
const creditIndex = frames.length - 1;
const movieBlanks = creditIndex * 60 / fps;
let previous = -1;
for (let t = -bootBlanks; t <= movieBlanks + 240; t++) {
  packetReads.clear();
  const blank = machine.runFrame();
  if (t < 0) {
    assert.equal(packetReads.size, 0);
    continue;
  }
  const index = t === movieBlanks + 240 ? 0 : Math.min(creditIndex, Math.floor(t * fps / 60));
  const picture = frames[index];
  assert.equal(devices.videoMode, 1);
  assert.equal(devices.indexedHeight, 200);
  assert.equal(sha(devices.sheets[devices.pendingSheet].subarray(0, 64000)), picture.indexHash,
    'Indexed frame ' + index + ' at blank ' + blank.frame);
  assert.equal(sha(devices.image.data), picture.rgbaHash, 'Scanout at blank ' + blank.frame);
  assert.equal(blank.overruns, 0);
  assert(blank.idleCycles > 0, 'No cycle headroom at blank ' + blank.frame);
  assert.equal(blank.activeCycles + blank.idleCycles, N32_FRAME_CYCLES);
  if (previous !== index) {
    assert.equal(packetReads.size, picture.end - picture.start, 'Packet byte count at blank ' + blank.frame);
    for (let b = picture.start; b < picture.end; b++) assert(packetReads.has(b), 'Missing ROM byte ' + b);
  } else assert.equal(packetReads.size, 0);
  measure('all playback blanks', blank.activeCycles, blank.frame);
  if (t <= movieBlanks) measure('first frame through credits onset', blank.activeCycles, blank.frame);
  measure(previous !== index ? 'decode blanks' : 'hold blanks', blank.activeCycles, blank.frame);
  previous = index;
}
devices.dispose();
console.log('49 reference pictures, 240 credit blanks, replay, ROM reads and host-link guard passed.');
for (const [name, data] of metrics)
  console.log(name, { blanks: data.count, mean: data.total / data.count, peak: data.peak, peakBlank: data.peakBlank });
