#pragma once
#include "ritmo.hpp"

// O relógio das decisões também governa os sorteios periódicos que usam a
// mesma fila da IA. Atualizações gráficas extras reaproveitam a amostra.
namespace sorteios {
using namespace ps2;
inline bool amostrar() {
    static uint64_t ultima=0;
    static unsigned fase=0;
    static bool passo=true;
    if (!ritmo::ativo()) { ultima=0; return true; }
    const auto f=frame_count();
    if (f!=ultima) {
        if (!ultima || f!=ultima+1) fase=7;
        ultima=f;
        fase+=5;
        passo=fase>=12;
        if (passo) fase-=12;
    }
    return passo;
}
struct Efeito {
    uint64_t frame=0;
    unsigned pos=0, total=0;
    uint64_t valores[64]{};
    bool reutilizar(uint64_t &valor) {
        auto f=frame_count();
        bool passo=amostrar();
        if (frame!=f) {
            pos=0;
            if (passo) total=0;
            frame=f;
        }
        if (passo || pos>=total) return false;
        valor=valores[pos++];
        return true;
    }
    void guardar(uint64_t valor) {
        if (amostrar() && total<64) valores[total++]=valor;
    }
};
inline Efeito efeito;
}
