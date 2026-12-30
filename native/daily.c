/* Exact daily scoring kernel. See METRICS.md for the input and ownership contract. */
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#ifdef _WIN32
#define EXPORT __declspec(dllexport)
#else
#define EXPORT
#endif

typedef struct { uint32_t cohort, day; uint64_t views; } Point;
_Static_assert(sizeof(Point) == 16 && offsetof(Point, views) == 8, "unsupported layout");

static uint64_t baseline4(const uint64_t *days, size_t n) {
    uint64_t sorted[12];
    if (n < 3) return 0;
    for (size_t i = 0; i < n; ++i) {
        size_t j = i;
        while (j && sorted[j-1] > days[i]) {
            sorted[j] = sorted[j-1];
            --j;
        }
        sorted[j] = days[i];
    }
    return sorted[(n-1)/2] + sorted[n/2];
}

EXPORT int fs_daily(const Point *p, size_t n, uint64_t *out) {
    if (!n) return 0;
    if (!p || !out || n > PTRDIFF_MAX / sizeof(Point)) return 3;
    for (size_t i = 0; i < n; ++i) {
        if (!p[i].day || p[i].day > 3652059 || p[i].views > UINT64_C(9007199254740991)) return 1;
        if (i) {
            const Point a = p[i-1], b = p[i];
            if (a.cohort > b.cohort || (a.cohort == b.cohort &&
                (a.day > b.day || (a.day == b.day && a.views > b.views)))) return 2;
        }
    }
    uint64_t history[12];
    size_t count = 0;
    for (size_t i = 0; i < n;) {
        if (!i || p[i-1].cohort != p[i].cohort) count = 0;
        size_t end = i + 1;
        while (end < n && p[end].cohort == p[i].cohort && p[end].day == p[i].day) ++end;
        const uint64_t q = baseline4(history, count);
        for (size_t k = i; k < end; ++k) {
            const uint64_t result = count < 3 ? 0 : !q ? 1 : 2 + (4 * p[k].views >= 3 * q);
            out[k] = (q << 2) | result;
        }
        if (count == 12) {
            memmove(history, history + 1, 11 * sizeof(*history));
            count = 11;
        }
        history[count++] = p[i + (end-i-1)/2].views + p[i + (end-i)/2].views;
        i = end;
    }
    return 0;
}
