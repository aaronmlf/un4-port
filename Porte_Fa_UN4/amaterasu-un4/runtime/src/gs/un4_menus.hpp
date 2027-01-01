#pragma once
#include "gs.hpp"
#include "ps2/video.hpp"
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>

// PAL SLES_554.81. Identify a page from its first textured draw after the
// main clear. Addresses alone are reused by several menus and transitions.
namespace ps2::gs::un4_menu {
enum class Page { original, title, modes, fighters, stages, options, versus };
struct Bounds {
    float left = 1e6f, right = -1e6f, top = 1e6f, bottom = -1e6f;
    float u = 1e6f, v = 1e6f, endU = -1e6f, endV = -1e6f;
    float width() const { return right - left; }
    float mid() const { return (left + right) * .5f; }
};
inline bool near_px(float a, float b) { return std::fabs(a - b) < .6f; }
inline Page detect(unsigned id, unsigned tex, const Context &c, const Bounds &b) {
    if (id == 0x5c && tex == 0x3800 && near_px(b.u, 272) && near_px(b.v, 2) && b.width() > 510)
        return Page::title;
    if (id != 0x7c || tex != 0x3c00)
        return Page::original;
    if (near_px(b.u, 318) && near_px(b.v, 354) && near_px(b.endU, 484) && near_px(b.endV, 510))
        return Page::versus;
    if (c.scissor == 0x1860046011d000bull)
        return Page::modes;
    if (near_px(b.u, 4) && near_px(b.v, 144) && near_px(b.endU, 126) && near_px(b.endV, 222))
        return Page::fighters;
    if (near_px(b.u, 324) && near_px(b.v, 320) && near_px(b.endU, 512) && near_px(b.endV, 512))
        return Page::stages;
    if (near_px(b.u, 322) && near_px(b.v, 114) && b.width() > 510)
        return Page::options;
    return Page::original;
}
// 512 PAL units. The middle 384 units retain 4:3. Translation 0, 64 or
// 128 anchors an unscaled sprite at the left, center or right respectively.
struct Transform {
    float dx = 64, sx = .75f, dy = 0, sy = 1;
};
constexpr Transform full{0, 1};
inline Transform modes(unsigned id, unsigned tex, const Bounds &b, const Vertex &a) {
    if (id == 0x7c && tex == 0x3c00) {
        if (b.width() > 550)
            return full;
        // Street, flags and lanterns zoom together. The sky fills the gap
        // behind the circular selector. Never zoom the animated guide.
        if ((b.u >= 209 && (b.v < 3 || b.v >= 385)) || (near_px(b.u, 124) && b.v >= 507) ||
            (near_px(b.u, 168) && b.v >= 459))
            return {-30, 1.06f, -16, 1.06f / .75f};
        if (b.left >= 255 && near_px(b.u, 134) && near_px(b.v, 260))
            return {-215, 1.45f};
        if (b.left > 120 && b.left < 180 && near_px(b.u, 146) && near_px(b.v, 134))
            return {47};
    }
    if (id == 0x156 && tex == 0x39a0 && b.width() > 500)
        return full;
    if (id == 0x156 && (tex != 0x3c00 || a.u < 16))
        return {99};
    if (id == 0x156 && tex == 0x3c00 && a.v / 16 < 350)
        return {16};
    if (tex == 0x3310 || (id == 0x156 && tex == 0x3c00 && a.v / 16 >= 430))
        return {};
    if (id == 0x154 && tex == 0x39a0)
        return {108};
    return {35};
}
inline Transform fighters(unsigned id, unsigned tex, const Bounds &b) {
    // The match type dialog uses a nine-slice frame and individual glyphs.
    if (tex == 0x3310 ||
        (tex == 0x3c00 && ((id == 0x156 && near_px(b.u, 97) && near_px(b.v, 35)) ||
                            (id == 0x154 && b.u >= 64 && b.endU <= 105 && b.v >= 64 && b.endV <= 105))))
        return {};
    const float side = b.mid() < 256 ? 26.f : 102.f;
    if (id == 0x7c && tex == 0x3c00) {
        if (b.width() > 550)
            return full;
        if (near_px(b.u, b.endU) && near_px(b.v, b.endV))
            return full;
        // Side wheels, portraits and clouds. Keep the companion panel centered.
        if ((near_px(b.u, 4) && near_px(b.v, 144)) || (near_px(b.u, 272) && near_px(b.v, 146))) {
            if (b.left < 60)
                return {0};
            if (b.right > 450)
                return {128};
            return {};
        }
        // The large side wheels are fans sharing the same center vertex.
        if (b.u >= 368 && b.v >= 255 && (b.left > 257 || b.right < 255))
            return {side};
        if (b.endU - b.u > 158 && b.endV - b.v > 245)
            return {side};
    }
    if (id == 0x154 || id == 0x156) {
        if (b.top < 75)
            return {b.left < 100 ? 8.f : 110.f};
        if (b.top > 414)
            return {112};
        if (b.left >= 205 && b.right <= 307 && b.top > 320)
            return {};
        return {side};
    }
    return {};
}
inline Transform stages(unsigned id, unsigned tex, const Bounds &b) {
    if (id == 0x7c) {
        if (b.width() > 550)
            return full;
        // Connected background gradient and the cut-out for the stage photo.
        if ((b.u >= 471 && b.endU <= 501 && b.endV <= 125) ||
            (b.u >= 289 && b.endU >= 509 && b.left > 230 && b.right > 510))
            return full;
        if (b.width() > 380 && b.endV >= 510)
            return {66, .87f};
        if (b.top > 320 && b.bottom < 420)
            return {}; // carousel
        if (b.u >= 368 && b.v >= 127 && b.endV < 256)
            return {b.mid() < 240 ? 0.f : 124.f};
        if (b.top > 350)
            return {0};
        return {12};
    }
    if (id == 0x156) {
        if (tex == 0x3a00)
            return {113};
        if (b.top < 90)
            return {12};
        if (b.top > 410)
            return {111};
    }
    return {};
}
// The settings panel replaces the VS atlas in the same GS slot, after drawing
// the fighters. Its columns, arrows and handicap pips share a single canvas.
inline bool settings_start(unsigned id, unsigned tex, const Bounds &b) {
    return id == 0x7c && tex == 0x3c00 &&
        ((near_px(b.u, 2) && near_px(b.v, 2) && near_px(b.endU, 254) && near_px(b.endV, 158)) ||
         (near_px(b.u, 436) && near_px(b.v, 434) && near_px(b.endU, 450) && near_px(b.endV, 510)));
}
inline Transform versus(unsigned id, unsigned tex, const Bounds &b, bool settings) {
    if (settings) {
        if (tex == 0x39a0 && b.width() >= 508) return full;
        return {};
    }
    if (id == 0x7c) {
        if (tex == 0x3c40 || (tex == 0x3c00 && b.top < 65)) return {};
        if (tex == 0x3c00) return {b.mid() < 256 ? 24.f : 104.f};
        return full;
    }
    if (tex == 0x3c00 && b.top < 100) return {};
    // Text in the two jutsu lists belongs to its player's panel.
    return {b.mid() < 256 ? 24.f : 104.f};
}
inline Transform options(unsigned id, unsigned tex, const Bounds &b) {
    if (b.width() > 508)
        return full;
    if (id == 0x7c && b.u >= 375 && b.endV <= 240)
        return {0};
    if (id == 0x7c && near_px(b.u, 46) && near_px(b.v, 40))
        return {b.mid() < 180 ? 0.f : b.mid() > 330 ? 128.f : 64.f};
    if (id == 0x154 && tex == 0x3c00 && b.top < 10)
        return {0};
    if (id == 0x156 && tex == 0x39a0)
        return {112};
    return {};
}
inline const Vertex *adjust(const Context &c, unsigned id, const Vertex *v, int count, Vertex (&out)[3]) {
    static Page page = Page::original;
    static bool first = false, settings = false;
    const float ox = c.xyoffset & 65535, oy = (c.xyoffset >> 32) & 65535;
    if (id == 6 && count == 2 && v[1].x >= v[0].x + 510 * 16 && v[1].y >= v[0].y + 447 * 16) {
        first = true;
        settings = false;
        return v;
    }
    if (first && !(id & 0x10)) {
        first = false;
        page = Page::original;
        set_menu_layout(false);
    }
    // The title's button shadows are untextured triangles.
    if (!(id & 0x10) && !(page == Page::title && id == 0x44))
        return v;
    if (!first && page == Page::original)
        return v;
    Bounds b;
    for (int i = 0; i < count; i++) {
        const auto &p = v[i];
        const auto x = (p.x - ox) / 16, y = (p.y - oy) / 16;
        if ((id & 0x10) && !(id & 256) && (!std::isfinite(p.q) || p.q == 0))
            return v;
        float u = !(id & 0x10) ? 0
                  : id & 256   ? p.u / 16.f
                               : p.s * 512 / p.q,
              t = !(id & 0x10) ? 0
                  : id & 256   ? p.v / 16.f
                               : p.t * 512 / p.q;
        b.left = std::min(b.left, x);
        b.right = std::max(b.right, x);
        b.top = std::min(b.top, y);
        b.bottom = std::max(b.bottom, y);
        b.u = std::min(b.u, u);
        b.endU = std::max(b.endU, u);
        b.v = std::min(b.v, t);
        b.endV = std::max(b.endV, t);
    }
    const unsigned tex = c.tex0 & 16383;
    if (first) {
        first = false;
        const auto next = detect(id, tex, c, b);
        static const bool trace = std::getenv("PN_VIDEO_TRACE") != nullptr;
        if (trace && next != page) {
            constexpr const char *names[] = {"4:3", "title", "modes", "fighters", "stages", "options", "versus"};
            std::fprintf(stderr, "[video] menu PAL %s\n", names[static_cast<unsigned>(next)]);
        }
        page = next;
        set_menu_layout(page != Page::original);
    }
    Transform tr;
    switch (page) {
    case Page::original:
        return v;
    case Page::title:
        if (b.width() > 550)
            return v;
        break;
    case Page::modes:
        tr = modes(id, tex, b, v[0]);
        break;
    case Page::fighters:
        tr = fighters(id, tex, b);
        break;
    case Page::stages:
        tr = stages(id, tex, b);
        break;
    case Page::versus:
        settings = settings || settings_start(id, tex, b);
        tr = versus(id, tex, b, settings);
        break;
    case Page::options:
        tr = options(id, tex, b);
        break;
    }
    for (int i = 0; i < count; i++) {
        out[i] = v[i];
        out[i].x = static_cast<unsigned>(std::clamp(ox + tr.sx * (v[i].x - ox) + 16 * tr.dx + .5f, 0.f, 65535.f));
        out[i].y = static_cast<unsigned>(std::clamp(oy + tr.sy * (v[i].y - oy) + 16 * tr.dy + .5f, 0.f, 65535.f));
    }
    return out;
}
} // namespace ps2::gs::un4_menu
