#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "../../src/services/live_frame.h"

int main(void)
{
    velapet_snapshot_t pet = {0};
    uint8_t out[VP_LIVE_BYTES];
    const uint8_t vector[] = {
        1, 0x37, 254, 255, 0x78, 0x56, 0x34, 0x12, 0xa0, 15,
        2, 1, 1, 0, 1, 0, 2, 1, 2, 0
    };
    pet.level = 258;
    pet.total_steps = 0x12345678;
    pet.exp = 65537;
    pet.exp_to_next = 131330;
    live_encode(out, 254, &pet, 1, VELAPET_ACTIVITY_WALKING, 4000);
    assert(sizeof(vector) == sizeof(out) && !memcmp(out, vector, sizeof(out)));
    live_encode(out, 255, NULL, 1, VELAPET_ACTIVITY_UNKNOWN, 0);
    assert(out[1] == 0 && out[3] == 255);
    for (unsigned i = 4; i < sizeof(out); ++i) assert(!out[i]);
    pet.total_steps = UINT64_MAX;
    live_encode(out, 0, &pet, 1, VELAPET_ACTIVITY_STILL, 0);
    assert(out[1] == 0x14);
    pet.total_steps = 0;
    live_encode(out, 1, &pet, 1, VELAPET_ACTIVITY_STILL, 0);
    assert(out[1] == 0x15);
    live_encode(out, 2, &pet, 0, VELAPET_ACTIVITY_UNKNOWN, 0);
    assert(out[1] == 4);
    puts("PASS watch telemetry v1");
    return 0;
}
