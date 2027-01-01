#pragma once
#include "ps2/system.hpp"
#include "ps2/memory.hpp"
#include <cstdio>
#include <cstdlib>

// Sonda exclusiva do ensaio de Free Battle. Reproduz os botões sorteados
// pela mesma fila do --press. Não escreve no placar, na vida ou na RAM.
namespace qte_teste {
using namespace ps2;
inline void painel(uint32_t q) {
    static const bool medir=std::getenv("UN4_QTE") && std::getenv("UN4_TREINO");
    if (!medir || q<0x8ce600 || q>=kRamSize-750 || q!=ld32(0x628500) ||
        !ld32(0x628480) || ld16(q+128)==65535) return;
    const auto f=frame_count();
    static bool enviado=false;
    if (!enviado && std::getenv("UN4_QTE_BOTOES")) {
        constexpr unsigned bits[]={12,14,13,15,4,6,5,7};
        for (unsigned i=0;i<10;i++) if (ld8(q+234+i)>=8) return;
        for (unsigned i=0;i<10;i++) {
            auto botao=ld8(q+234+i);
            g_options.presses.push_back(Press{f+24+12*i,4,static_cast<uint16_t>(1u<<bits[botao])});
        }
        enviado=true;
    }
    std::fprintf(stderr,"[qte] %llu %u %u\n",(unsigned long long)f,ld16(q+136),ld16(q+138));
}
}
