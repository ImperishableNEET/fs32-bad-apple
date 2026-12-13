#include "libn32.h"

enum {
    VIDEO_MODE = 0x120,
    CLUT_INDEX = 0x124,
    CLUT_COLOR = 0x128,
    SPAN_TO = 0x174,
    SPAN_INK = 0x178,
    SPAN_COMMAND = 0x17c,
    SCANOUT_SHEET = 0x180,
    FILM_BLANKS = 60,
    FILM_FPS = 24,
    FILM_FRAMES = 48,
    CREDIT_BLANKS = 4 * FILM_BLANKS
};

extern const uint32_t calibration_offsets[];
extern const uint32_t calibration_spans[];

static void present(unsigned frame)
{
    const uint32_t *span = calibration_spans + calibration_offsets[frame];
    const uint32_t *end = calibration_spans + calibration_offsets[frame + 1];

    n32_write(N32_FRAME_DEADLINE, 1);
    while (span != end) {
        uint32_t word = *span++;
        unsigned x = word & 511;
        unsigned row = (word >> 9) & 255;
        n32_write(SPAN_TO, (row << 16) | x);
        n32_write(SPAN_INK, word >> 26);
        n32_write(SPAN_COMMAND, ((word >> 17) & 511) + 1);
    }
    n32_write(SCANOUT_SHEET, 0);
    n32_write(N32_FRAME_COMPLETE, 1);
}

static void wait_blanks(unsigned count)
{
    uint32_t start = n32_vblanks;
    while (n32_vblanks - start < count)
        n32_wait_irq();
}

void n32_main(void)
{
    n32_write(VIDEO_MODE, 1);
    n32_write(CLUT_INDEX, 0);
    n32_write(CLUT_COLOR, 0x000000);
    n32_write(CLUT_INDEX, 1);
    n32_write(CLUT_COLOR, 0xffffff);
    n32_enable_vblank();

    for (;;) {
        // Round the picture times up to vblank edges: hold for 3, 2, 3, 2...
        // The first packet covers the whole sheet, including on replay.
        for (unsigned frame = 0; frame < FILM_FRAMES; frame++) {
            present(frame);
            wait_blanks(FILM_BLANKS / FILM_FPS + (frame % 2 == 0));
        }
        present(FILM_FRAMES);
        wait_blanks(CREDIT_BLANKS);
    }
}
