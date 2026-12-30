#include <stdint.h>
#include <stddef.h>
#ifdef _WIN32
#define EXPORT __declspec(dllexport)
#else
#define EXPORT
#endif
#ifdef __cplusplus
extern "C"
#endif
/* Borrow two readable buffers of exactly n bytes. No allocation or retention. */
EXPORT uint64_t fs_delta(const uint8_t *a, const uint8_t *b, size_t n) {
    if (!a || !b || n > UINT64_MAX / 255) return UINT64_MAX;
    uint64_t total = 0;
    for (size_t i=0; i<n; ++i) {
        int d = (int)a[i] - (int)b[i];
        total += (uint64_t)(d < 0 ? -d : d);
    }
    return total;
}
