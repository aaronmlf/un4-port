#pragma once
#include "ps2/system.hpp"
#include "ps2/memory.hpp"
#include <chrono>
#include <cstdlib>
#include <cstdio>

namespace especial {
using namespace ps2;
// Exclusivo do estado de Free Battle validado pelo laboratório, SLES_554.81.
// 0x331508 grava o objeto de especial no GP - 0x56f0. Os objetos
// de outros efeitos (câmera lenta, impacto) não devem mudar o modo.
// Início da câmera lenta do golpe de Naruto, antes de o gerenciador existir.
// Ambas as direções são possíveis. Estes lutadores são do estado de laboratório.
inline bool preparando(uint32_t alvo, uint32_t atacante) {
    return ld16(alvo+0x186)==5 && ld16(alvo+0x188)==59 &&
           ld16(atacante+0x186)==8 && ld16(atacante+0x188)==4 &&
           ld32(alvo+0x1a8)==0x3d4ccccd && ld32(atacante+0x1a8)==0x3d4ccccd;
}
inline void tick() {
    static const bool corrigir = std::getenv("UN4_CORRIGIR") != nullptr;
    static const bool medir = std::getenv("UN4_UJ_LOG") != nullptr;
    if (!corrigir && !medir) return;
    const auto frame = frame_count();
    const auto p = ld32(0x628480);
    const bool valido = ld32(0x6d71a0)==0x74746142 && ld32(0x628208)==0x8ce600 &&
                         (p==0 || (!(p&15u) && p>=0x8ce600 && p<kRamSize-0x100));
    if (!valido) {
        std::fprintf(stderr,"[uj] perfil desconhecido em %llu\n",(unsigned long long)frame);
        halt("perfil desconhecido no teste de especial");
        return;
    }
    const auto a=ld32(0xb58624), b=ld32(0xb58628);
    const bool par=a>=0x8ce600 && a<kRamSize-0x200 && b>=0x8ce600 && b<kRamSize-0x200;
    const bool especial = p!=0 || (par && (preparando(a,b) || preparando(b,a)));
    if (corrigir) {
        g_options.pal=especial;
        st8(0x8ce601,especial?2:1);
        st32(0xb58a10,especial?0x51eb8u:0x22222u);
    }
    static int anterior=-1;
    if (medir || anterior!=int(especial)) {
        const auto micros = std::chrono::duration_cast<std::chrono::microseconds>(
            std::chrono::steady_clock::now().time_since_epoch()).count();
        std::fprintf(stderr,"[uj] %llu %x %u %u %u %u %u %u %x %lld\n",
            (unsigned long long)frame,p,g_options.pal?50:60,ld8(0x8ce601),ld32(0xb58a10),
            ld32(0xb58a00),p?ld16(p+0x2c):0,p?ld16(p+0x38):0,ld32(0x628500),(long long)micros);
    }
    anterior=int(especial);
}
}
