const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const sdk = path.resolve(__dirname, '../public-build/field-station-32/machine');
const {FieldCPU} = require(path.join(sdk, 'cpu.js'));
const filename = process.argv[2];
assert(filename, 'Usage: node test_guest.cjs <guest video cartridge>');
const cart = fs.readFileSync(filename);
assert.equal(cart.toString('ascii', 0, 4), 'FC32');

const firmware = cart.subarray(24, 24 + cart.readUInt32LE(8));
let cursor = 24 + firmware.length + cart.readUInt32LE(12) + cart.readUInt32LE(16);
const assets = new Map();
for (let i = 0; i < cart.readUInt32LE(20); i++) {
  const nameLength = cart.readUInt16LE(cursor);
  const length = cart.readUInt32LE(cursor + 2);
  cursor += 6;
  const name = cart.toString('utf8', cursor, cursor + nameLength);
  cursor += nameLength;
  assets.set(name, cart.subarray(cursor, cursor + length));
  cursor += length;
}
assert(assets.has('guest-video.sdk'), 'This cartridge needs --guest');
const directory = assets.get('directory.bin');
const packets = assets.get('frames.bin');
const screen = Buffer.alloc(64000);
const expected = Buffer.alloc(64000);
let destination, ink, writes;
const guest = new FieldCPU(firmware, {
  service(call) {
    assert(call === 0 || call === 1);
  },
  write(address, value) {
    switch (address) {
      case 0xffff0174: destination = value; break;
      case 0xffff0178: ink = value; break;
      case 0xffff017c: {
        const x = destination & 511;
        const y = destination >>> 16;
        assert(value > 0 && x + value <= 320 && y < 200 && ink <= 1);
        screen.fill(ink, y * 320 + x, y * 320 + x + value);
        ++writes;
        break;
      }
      default: assert.fail('Unexpected MMIO write to ' + address.toString(16));
    }
  }
});

let peak = 0;
let total = 0;
const pictures = directory.length / 4 - 1;
const blankBudget = 100000;
for (let picture = 0; picture < pictures; picture++) {
  const start = directory.readUInt32LE(picture * 4);
  const end = directory.readUInt32LE((picture + 1) * 4);
  const spanCount = (end - start) / 4;
  guest.ram.set(packets.subarray(start, end), 4);
  guest.data.setUint32(0, spanCount + 1, true);

  for (let offset = start; offset < end; offset += 4) {
    const word = packets.readUInt32LE(offset);
    const index = ((word >>> 9) & 255) * 320 + (word & 511);
    expected.fill(word >>> 26, index, index + ((word >>> 17) & 511) + 1);
  }

  writes = 0;
  let steps = 1;
  while (guest.run(1) !== 'wait') {
    assert(++steps <= blankBudget, 'Frame exceeded the vertical blank budget');
  }
  assert.equal(guest.data.getUint32(0, true), 0);
  assert.equal(writes, spanCount);
  assert(screen.equals(expected), 'Guest and reference pixels differ at picture ' + picture);
  peak = Math.max(peak, steps);
  total += steps;
}
console.log({pictures, peak, mean: Math.round(total / pictures), blankBudget});
