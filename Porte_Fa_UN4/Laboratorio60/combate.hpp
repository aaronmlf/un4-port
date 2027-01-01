#pragma once
#include "ritmo.hpp"
namespace combate {
using namespace ps2;
inline int lado(uint32_t p) {
    for(int i=0;i<2;i++) if(p && p==ld32(0xb58624u+4*i)) return i;
    return -1;
}
inline bool decide(uint32_t p) {
    const auto i=lado(p);
    if (i<0) return true;
    const auto pad=ld32(p+0x24);
    if (pad!=ld32(0xb58630u+4*i) || !pad || pad>=kRamSize-0x100) return true;
    static const bool treino=std::getenv("UN4_TREINO")!=nullptr;
    static const bool medir=std::getenv("UN4_DADOS")!=nullptr;
    static const bool normal=std::getenv("UN4_IA_BRUTA")!=nullptr;
    struct Contador { unsigned fase=7; uint64_t ultimo=0; };
    static Contador contadores[2];
    auto &c=contadores[i];
    const auto f=frame_count();
    if(std::getenv("UN4_CPU_TRACE")) {
        std::fprintf(stderr,"[dados] %llu",(unsigned long long)f);
        for(int j=0;j<416;j+=4) std::fprintf(stderr," %x",ld32(0x8837a0u+0x1a0u*i+j));
        std::fprintf(stderr,"\n");
    }
    bool calcular=true;
    if (!normal && ritmo::ativo()) {
        if (!c.ultimo || f>c.ultimo+1 || f<c.ultimo) c.fase=7;
        if (f==c.ultimo) calcular=false;
        else { c.fase+=5; calcular=c.fase>=12; if(calcular)c.fase-=12; }
        c.ultimo=f;
    } else c={};
    if (treino) calcular=false;
    if(medir) std::fprintf(stderr,"[ia] %llu %d %d %x %x %x\n",(unsigned long long)f,i,calcular,p,pad,ld32(0x8837b0u+0x1a0u*i));
    if (!calcular) {
        // O jogo limpa o comando a cada passagem. Preservar direção, sem repetir apertos.
        auto vetor=0x8837a0u+0x1a0u*i;
        st32(pad+0xac,treino?0:(ld32(vetor+16)&15u));
        st32(pad+0xb0,treino?0:ld32(vetor));
        st32(pad+0xb4,treino?0:ld32(vetor+4));
    }
    return calcular;
}
}
