#pragma once
#include <atomic>
#include <cstdlib>
#include <string>

// Shared by the emulation thread and the presentation thread. The game can
// alternate PAL and 60 inside a single session, independently of interpolation.
namespace un4_stats {
inline std::atomic<bool> battle{false};
inline std::atomic<unsigned> target{50}, draws{0}, images{0}, ticks{0}, shown{0};
inline const char* mode() {
    if (target.load()==60) return "60 REAL";
    if (std::getenv("UN4_CORRIGIR")) return "BETA / PAL";
    const auto rate=std::getenv("PN_QUADROS");
    return rate && std::atoi(rate)>0 ? "INTERP" : "PAL";
}
inline std::string label() {
    return std::string(mode())+"   |   "+std::to_string(images.load())+" render   "+
        std::to_string(ticks.load())+"/"+std::to_string(target.load())+" Hz   "+
        std::to_string(shown.load())+" tela";
}
}
