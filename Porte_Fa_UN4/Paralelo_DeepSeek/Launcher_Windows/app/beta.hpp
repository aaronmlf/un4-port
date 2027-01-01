#pragma once
#include "ps2/system.hpp"
#include "ps2/memory.hpp"
#include <cstdio>
#include <cstdlib>

// Somente no perfil experimental SLES_554.81. Começa em PAL.
// Sem escrever no controlador se o overlay mudou ou a cena o desalocou.
namespace beta {
using namespace ps2;
inline bool golpe(uint32_t alvo, uint32_t atacante) {
    return ld16(alvo+0x186)==5 && ld16(alvo+0x188)==59 &&
           ld16(atacante+0x186)==8 && ld16(atacante+0x188)==4 &&
           ld32(alvo+0x1a8)==0x3d4ccccd && ld32(atacante+0x1a8)==0x3d4ccccd;
}
inline bool lutador(uint32_t p, uint32_t pad) {
    return p>=0x8ce600 && p<kRamSize-0x1000 && !(p&15) &&
           pad>=0x8ce600 && pad<kRamSize-0x100 && ld32(p+0x24)==pad;
}
inline void tick() {
    static const bool enabled=std::getenv("UN4_CORRIGIR")!=nullptr;
    if (!enabled) return;
    static bool ativo=false;
    const bool arena=ld32(0x6d71a0)==0x74746142 && ld32(0x628208)==0x8ce600;
    const auto timer=arena?ld32(0xb58a10):0;
    const auto espera=arena?ld8(0x8ce601):0;
    const auto a=ld32(0xb58624), b=ld32(0xb58628);
    const bool par=arena && a!=b && lutador(a,ld32(0xb58630)) && lutador(b,ld32(0xb58634));
    // A quick save made at 60 can be loaded from the PAL title screen.
    const bool retomada=par && timer==0x22222 && espera==1;
    const bool conhecido=retomada || ((timer==0x51eb8 || (ativo && timer==0x22222)) &&
        (espera==2 || (ativo && espera==1)));
    const bool especial=par && (ld32(0x628480) || golpe(a,b) || golpe(b,a));
    const bool jogo=par && conhecido && ld32(0xb58a00)>0 && !especial;
    if (jogo) {
        st8(0x8ce601,1);
        st32(0xb58a10,0x22222);
    } else if ((ativo || retomada) && arena) {
        if (espera==1) st8(0x8ce601,2);
        if (timer==0x22222) st32(0xb58a10,0x51eb8);
    }
    g_options.pal=!jogo;
    const char *motivo=!arena?"fora-da-arena":!par?"lutadores":!conhecido?"controle":
        especial?"especial":!jogo?"relogio":"luta";
    static const char* anterior=nullptr;
    if (anterior!=motivo || ativo!=jogo || frame_count()==1)
        std::fprintf(stderr,"[beta] quadro=%llu modo=%s motivo=%s espera=%u passo=%u\n",
            (unsigned long long)frame_count(),jogo?"60-real":"PAL",motivo,arena?ld8(0x8ce601):0,arena?ld32(0xb58a10):0);
    anterior=motivo;
    ativo=jogo;
}
}
