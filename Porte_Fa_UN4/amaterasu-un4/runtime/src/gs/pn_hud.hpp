#pragma once
// [Projeto N] Interface na proporcao certa em 16:9: a imagem e esticada para 16:9, entao os desenhos 2D da interface
// (barras de vida, retratos, mapa, textos) sao estreitados para 3/4 da largura antes de ir para a GPU.
#include "gs.hpp"

#include <cstdint>
#include <vector>

namespace ps2::gs::hud {
void set_enabled(bool on);
bool enabled();
// Chamado para cada primitiva; devolve os vertices a usar (os proprios, se nada muda).
const Vertex *adjust(const State &s, const Vertex *v, int count, Vertex (&copy)[3]);
// Camadas de interface guardadas para voltarem por cima de faixas de tela inteira (ex.: barras de cinema).
struct Layer { State state; Vertex v[3]; int count = 0; std::uint32_t clut = 0; float x0 = 0, y0 = 0, x1 = 0, y1 = 0; };
bool last_record();
void add_layer(const State &s, const Vertex *v, int count, std::uint32_t clut);
bool take_replay();
const std::vector<Layer> &layers();
}
