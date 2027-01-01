#pragma once

#include <algorithm>
#include <atomic>
#include <cstdint>

namespace ps2::un4_audio {

enum class Bus : unsigned { unknown, voice, music, effects };

inline constexpr unsigned unity = 100;
inline constexpr std::uint32_t unity_mix = 0x646464;
inline std::atomic<std::uint32_t> mix{unity_mix};

inline void set_volumes(int voice, int music, int effects) {
    const auto byte = [](int pct) { return static_cast<std::uint32_t>(std::clamp(pct, 0, 100)); };
    mix.store(byte(voice) | (byte(music) << 8) | (byte(effects) << 16), std::memory_order_relaxed);
}

inline unsigned gain(std::uint32_t volumes, Bus bus) {
    if (bus == Bus::unknown) return unity;
    return (volumes >> ((static_cast<unsigned>(bus) - 1) * 8)) & 0xFFu;
}

// PAL fingerprints over the first 256 bytes of the sample at key-on.
inline Bus sample_bus(std::uint64_t fingerprint) {
    switch (fingerprint) {
    case 0xacc74e4f790bab26ull:  // SNDDATA 0.64 / 55.64, mode selector cursor
    case 0x7eeaac98b4fcfbcfull:  // SNDDATA 0.68 / 55.68, repeated Rasengan contact
        return Bus::effects;
    case 0x301199f521a316a7ull:  // SNDDATA 39.57, Naruto's combat exertion
    case 0xf07a5e884a0d0609ull:  // the same sample replaced in Demo V8 PAL
        return Bus::voice;
    default:
        return Bus::unknown;
    }
}

// Add only the difference to the original mix. The emulated SPU registers,
// buffers and interrupts must continue to see the original samples.
inline std::int32_t adjustment(std::int32_t sample, unsigned percent) {
    return sample * (static_cast<int>(percent) - static_cast<int>(unity)) / static_cast<int>(unity);
}

}
