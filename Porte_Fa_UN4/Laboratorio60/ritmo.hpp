#pragma once
#include "ps2/system.hpp"
#include "ps2/memory.hpp"
#include <cstdio>
#include <bit>
#include <cstdlib>

namespace ritmo {
using namespace ps2;
inline bool ativo() {
    static const bool enabled = std::getenv("UN4_CORRIGIR") != nullptr;
    return enabled && !g_options.pal;
}
inline uint32_t tempo(uint32_t bits) {
    if (!ativo()) return bits;
    return std::bit_cast<uint32_t>(std::bit_cast<float>(bits) * (25.f/60.f));
}
inline void lutador(uint32_t p) {
    st32(p+0x1a4,tempo(ld32(p+0x1a4)));
    const auto f=frame_count();
    if (std::getenv("UN4_DADOS")) {
        std::fprintf(stderr,"[luta] %llu %x %u %u %u %u %u %g %g %g %g %g %g %g\n",
            (unsigned long long)f,p,ld32(0xb58a00),ld16(p+0x186),ld16(p+0x188),
            ld16(p+0xb7a),ld16(ld32(p+0xe60)+0x94),std::bit_cast<float>(ld32(p+0x1c8)),
            std::bit_cast<float>(ld32(p+0x1a4)),std::bit_cast<float>(ld32(p+0x6c)),
            std::bit_cast<float>(ld32(p+0x30)),std::bit_cast<float>(ld32(p+0x34)),
            std::bit_cast<float>(ld32(p+0x38)),std::bit_cast<float>(ld32(p+0x31c)));
    }
}
}
