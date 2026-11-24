#ifndef __TUXEDO_CONSTANTS_H__
#define __TUXEDO_CONSTANTS_H__
#include <cstddef>

namespace constants {
    constexpr std::size_t MIN_FILTER_BARS = 60;
    constexpr std::size_t MIN_AVERAGE_BARS = MIN_FILTER_BARS;
    constexpr std::size_t MIN_WINDOW_SIZE = 7;
}

#endif