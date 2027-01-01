#pragma once
#include "ritmo.hpp"

namespace impacto {
using namespace ps2;
// Cada lutador é atualizado a 60 Hz. Os dois compartilham uma única
// janela de contato a 25 Hz, ancorada no início da sequência de ataque.
inline uint64_t inicio=0;
inline void atualizar() {
    if (!ritmo::ativo()) { inicio=0; return; }
    static uint64_t anterior=0;
    static bool em_ataque=false;
    const auto f=frame_count();
    if (anterior==f) return;
    if (!anterior || f<anterior) { inicio=f; em_ataque=false; }
    anterior=f;
    bool atacando=false;
    for (auto slot : {0xb58624u,0xb58628u}) {
        auto p=ld32(slot);
        if (p>=0x8ce600 && p<kRamSize-0x200 && ld16(p+0x186)==8)
            atacando=true;
    }
    if (atacando && !em_ataque) inicio=f;
    em_ataque=atacando;
    if (std::getenv("UN4_RASTRO")) std::fprintf(stderr,"[janela] %llu %llu %d %d\n",(unsigned long long)f,(unsigned long long)inicio,atacando,int(((f-inicio)*5)%12<5));
}
inline bool passo() {
    return !ritmo::ativo() || ((frame_count()-inicio)*5)%12<5;
}
}
