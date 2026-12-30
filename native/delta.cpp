#include <functional>
#include <cstddef>
#include <cstdint>
#include <numeric>
#include <cstdlib>
#ifdef _WIN32
#define EXPORT __declspec(dllexport)
#else
#define EXPORT
#endif
extern "C" EXPORT std::uint64_t fs_delta(const unsigned char* a, const unsigned char* b, std::size_t n) noexcept {
    if (!a || !b || n > UINT64_MAX/255) return UINT64_MAX;
    return std::inner_product(a, a+n, b, std::uint64_t{0}, std::plus<>{},
        [](int x, int y) { return std::abs(x-y); });
}
