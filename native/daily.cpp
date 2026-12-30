// Borrowed sorted groups, exact integer medians. See METRICS.md.
#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <tuple>
#ifdef _WIN32
#define EXPORT __declspec(dllexport)
#else
#define EXPORT
#endif

struct Point {
    std::uint32_t cohort, day;
    std::uint64_t views;
};
static_assert(sizeof(Point) == 16 && offsetof(Point, views) == 8);

extern "C" EXPORT int fs_daily(const Point* p, std::size_t n, std::uint64_t* out) noexcept {
    if (!n) return 0;
    if (!p || !out || n > std::size_t(std::numeric_limits<std::ptrdiff_t>::max()) / sizeof(Point)) return 3;
    auto key = [](const Point& v) { return std::tie(v.cohort, v.day, v.views); };
    for (std::size_t i = 0; i < n; ++i) {
        if (!p[i].day || p[i].day > 3652059 || p[i].views > 9007199254740991ULL) return 1;
        if (i && key(p[i]) < key(p[i-1])) return 2;
    }
    std::array<std::uint64_t,12> history{};
    std::size_t length = 0, next = 0;
    for (std::size_t i = 0; i < n;) {
        if (!i || p[i-1].cohort != p[i].cohort) length = next = 0;
        auto end = i + 1;
        while (end < n && p[end].cohort == p[i].cohort && p[end].day == p[i].day) ++end;
        std::uint64_t q = 0;
        if (length >= 3) {
            auto sorted = history;
            std::sort(sorted.begin(), sorted.begin() + length);
            q = sorted[length/2] + sorted[(length-1)/2];
        }
        for (auto j = i; j < end; ++j) {
            auto flag = length < 3 ? 0 : !q ? 1 : 2 + (p[j].views * 4 >= q * 3);
            out[j] = (q << 2) | flag;
        }
        history[next] = p[i+(end-i)/2].views + p[i+(end-i-1)/2].views;
        next = (next+1) % history.size();
        length = std::min(length+1, history.size());
        i = end;
    }
    return 0;
}
