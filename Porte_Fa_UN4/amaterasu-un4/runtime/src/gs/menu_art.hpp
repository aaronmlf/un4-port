#pragma once

#include <algorithm>
#include <array>
#include <cstdint>
#include <vector>

namespace ps2::menu_art {

struct Image {
    std::uint32_t width = 0, height = 0;
    std::vector<std::uint8_t> rgba;
};

using Pair = std::array<Image, 2>;
const Pair &images();

struct Rect { float x, y, width, height; };
struct Layout { Rect center; std::array<Rect, 2> sides; };

// A 1920x1080 layout contains a 1440x1080 center and two 240x1080 sides.
inline Layout layout(float width, float height) {
    const float h = std::min(height, width * 9.0f / 16.0f);
    const float w = std::min(width, h * 16.0f / 9.0f);
    const float side = w * 0.125f;
    const float middle = w * 0.75f;
    const float x = (width - w) * 0.5f;
    const float y = (height - h) * 0.5f;
    return {{x + side, y, middle, h},
            {{{x, y, side, h}, {x + side + middle, y, side, h}}}};
}

}
