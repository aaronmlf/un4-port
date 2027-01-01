#pragma once

#include "iop.hpp"
#include "ps2/system.hpp"
#include "ps2/memory.hpp"
#include "ps2/un4_audio.hpp"
#include "../ipu/ipu.hpp"

#include <array>
#include <cstdio>
#include <cstdlib>

namespace ps2::iop::un4_cri {

// CRI_ADXI in the verified UN4 PAL profile. After a source supplies its PCM
// block, the mixer copies its coefficient to the stack at this instruction.
inline constexpr std::uint32_t mix_gain_pc = 0x2cca8;
inline constexpr std::uint32_t mix_gain_instruction = 0xac620000;
inline constexpr std::uint32_t mixer = 0x3afd0;
inline constexpr std::uint32_t pcm_samples = 512;

inline un4_audio::Bus source_bus(std::uint32_t source, std::uint32_t pcm) {
    switch (source) {
    case mixer:
        if (pcm == 0x40e00 || pcm == 0x41000) return un4_audio::Bus::music;
        break;
    case mixer + 4:
        if (pcm == 0x41200 || pcm == 0x41400) return un4_audio::Bus::music;
        break;
    case mixer + 24:
        if (pcm == 0x42600 || pcm == 0x42800) return un4_audio::Bus::voice;
        break;
    }
    return un4_audio::Bus::unknown;
}

inline std::uint32_t coefficient(const Cpu &cpu, std::uint32_t original) {
    static const bool trace = std::getenv("UN4_CRI_TRACE") != nullptr;
    const auto gains = un4_audio::mix.load(std::memory_order_relaxed);
    if (gains == un4_audio::unity_mix && !trace) return original;

    const auto source = cpu.r[17];
    if (cpu.r[23] != mixer || source != mixer + 4 * cpu.r[18] ||
        cpu.r[18] >= 32 || original > 255 || ipu::playing()) return original;

    const auto packet = cpu.r[16];
    if (packet < 0x1000 || packet > kRamSize - 8 || (packet & 3) ||
        ram32(packet + 4) != pcm_samples) return original;
    const auto pcm = ram32(packet);
    const auto bus = source_bus(source, pcm);
    if (bus == un4_audio::Bus::unknown) return original;
    // This CRI input is reused by in-engine special sequences. Their
    // streams may already contain impacts along with the dialogue.
    if (bus == un4_audio::Bus::voice && ld32(0x6d71a0) == 0x74746142u &&
        ld32(0x628208) == 0x8ce600u && ld32(0x628480)) return original;
    const auto volume = un4_audio::gain(gains, bus);

    if (trace) {
        static std::array<unsigned,32> reported{};
        static unsigned events;
        auto &last = reported[cpu.r[18]];
        if (events < 48 && last != volume + 1) {
            last = volume + 1;
            ++events;
            std::fprintf(stderr,"[cri-bus] frame=%llu slot=%u pcm=%05x bus=%u gain=%u%%\n",
                         static_cast<unsigned long long>(frame_count()), cpu.r[18], pcm,
                         static_cast<unsigned>(bus), volume);
        }
    }
    if (volume == un4_audio::unity) return original;
    return original * volume / un4_audio::unity;
}

}
