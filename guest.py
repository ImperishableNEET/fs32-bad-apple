"""Guest decoder for little-endian indexed span packets."""

INSTRUCTIONS_PER_SPAN = 16
# Allow for the dispatcher, acknowledgement and first-frame setup.
FRAME_OVERHEAD = 32
BLANK_BUDGET = 100_000


def firmware():
    code = bytearray()
    labels = {}
    branches = []

    def op(opcode, a=0, b=0, c=0):
        code.extend((opcode, a, b, c))

    def ldi(reg, value):
        op(1, reg, value & 255, value >> 8)

    def label(name):
        labels[name] = len(code) // 4

    def branch(name, reg=None):
        branches.append((len(code) + (1 if reg is None else 2), name))
        op(11) if reg is None else op(12, reg)

    # Persistent registers: zero, increments, masks, bit offsets and SPAN_TO.
    for reg, value in [(0, 0), (3, 1), (4, 9), (5, 16), (6, 17),
                       (7, 26), (8, 511), (9, 255), (10, 0xffff), (15, 4)]:
        ldi(reg, value)
    op(7, 10, 10, 5)
    ldi(11, 0x174)
    op(5, 10, 10, 11)
    op(14, 0)                       # Mount the cartridge.
    label('blank')
    op(14, 1)                       # Host transports a raw packet into RAM.
    op(9, 1, 0)                     # RAM[0] is span count + 1, or 0 when idle.
    branch('packet', 1)
    branch('wait')
    label('packet')
    op(3, 1, 1, 3)
    ldi(2, 4)
    branch('span', 1)
    branch('done')
    label('span')
    op(9, 11, 2)
    op(4, 12, 11, 8)                 # x
    op(8, 13, 11, 4)
    op(4, 13, 13, 9)                 # y
    op(7, 13, 13, 5)
    op(5, 12, 12, 13)
    op(10, 12, 10, 0)                # SPAN_TO
    op(8, 12, 11, 7)
    op(10, 12, 10, 4)                # SPAN_INK
    op(8, 12, 11, 6)
    op(4, 12, 12, 8)
    op(2, 12, 12, 3)
    op(10, 12, 10, 8)                # SPAN_COMMAND
    op(2, 2, 2, 15)
    op(3, 1, 1, 3)
    branch('span', 1)
    assert len(code) // 4 - labels['span'] == INSTRUCTIONS_PER_SPAN
    label('done')
    op(10, 0, 0)
    label('wait')
    op(13)
    branch('blank')
    for at, name in branches:
        code[at:at+2] = labels[name].to_bytes(2, 'little')
    return bytes(code)
