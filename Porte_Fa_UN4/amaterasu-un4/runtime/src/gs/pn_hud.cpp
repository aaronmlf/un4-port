#include "pn_hud.hpp"
#ifdef PN_UN4
#include "un4_menus.hpp"
#endif

#include "../gs/pn_texhash.hpp"
#include "ps2/system.hpp"
#include "ps2/video.hpp"

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <map>
#include <string>
#include <string_view>

namespace ps2::gs::hud {
namespace {
std::atomic<bool> g_on{std::getenv("PN_HUD") != nullptr};

// O jogo desenha o cenario, junta o brilho (textura 0x3800 cobrindo a tela inteira) e so depois a interface.
bool g_scene = false;    // o brilho deste quadro ja foi desenhado
bool g_started = false;  // a interface ja comecou
std::uint32_t g_frame = 10;
std::uint32_t g_battle = 0, g_field = 0, g_talk = 0;  // ultimo quadro em que cada tela foi reconhecida

// Texturas que identificam cada tela (nome PCSX2, so a parte da imagem; nenhuma muda com o idioma)
#ifdef PN_UN4
const char *const kBattleFrame = "12719cf1629c8708";
const char *const kFieldFrame = "145fbd02aa4a2e55";
const char *const kMapMarks = "5359d577dd1b4ad9";
const char *const kTimer = "47b7ddfa4f5d1b7e";
#else
const char *const kMapMarks = "570fb17c10a9ec58";
const char *const kTimer = "4e65077a8f1e01b";
const char *const kBattleFrame = "98d9b498b8518613";  // moldura das barras de vida
const char *const kFieldFrame = "f17b47fe29d82dc4";   // moldura dos retratos na aventura
#endif
const char *const kFightFrame = "f5b1f1f9ef377ef9";   // moldura da vida nos combates da aventura
const char *const kPartnerFrame = "84ad403834404028", *const kPartnerFace = "8bb6e6beda484059";  // ajudante, embaixo
const char *const kFieldCombo[] = {"313c52f21aff3845", "3d083c62517a5166", "5dadb6132ef4787d", "bb77588cde616822", "d05f664a19dc74db"};

bool name_bar(std::string_view name) {
#ifdef PN_UN4
    return name == "ab3874c04b71ed9a";  // Same speaker banner in the UN4 PAL profile.
#else
    return name == "f0529dd9a10b1ad";
#endif
}

// Pecas da interface da luta que o jogo desenha pela camera 3D: o ajuste de 16:9 da camera tambem as encolhe em direcao ao
// centro (a palavra "golpes" caia em cima do numero e o anel azul saia de cima da shuriken). Aqui isso e desfeito.
const char *const kRing[] = {"13b3269ea7210649", "1d6a639bbb68fd7"};
const char *const kCombo[] = {"a91795595204d36", "999f2ac0771dc111", "b055cba4cc021e2c", "b6b7068829f1d1b8", "b391e63ec934f3be"};  // en, fr, de, it, es
// Golpe especial: medidor do meio (J1/CPU, estrela e linha do tempo) e botoes dos cantos, na mesma imagem
const char *const kSpecialSides[] = {"7e8200d2ad5e3b74", "7337f328bafe42db", "1d80f74c4e5c05c0", "2703253fcf0e28a1", "380933b6eafcf2d9", "52fde41f157b64bb",
                                    "56238e69015dd154", "6afdee6fddd04daf", "6e2f15e06374904b", "88db58ac6ab2dc00", "a44147ac8c34b119", "b020b3f5f9fd2ee6",
                                    "b5fb1c9638ad3ab4", "b92888ce33359caf", "c26fbbbd3d077c00", "ed6ccc025e40b8dd", "f005d181c044110f"};  // rolo, baloes, "certo/erro" (5 idiomas)
const char *const kSpecial[] = {"868f7522fa5f1651", "f9e8c42fe76fe70", "59076fc5d43f5bd9", "be44a62acb1d254b", "1fb8184a8eff2ec5"};  // en, fr, de, it, es
template <std::size_t N> bool any_of(std::string_view name, const char *const (&list)[N]) {
    return std::any_of(list, list + N, [&](const char *n) { return name == n; });
}
bool recent(std::uint32_t when) { return g_frame - when <= 4; }

constexpr float kStay = -1.0f;
float side(float lo, float hi) { return hi <= 256.0f ? 0.0f : lo >= 256.0f ? 512.0f : 256.0f; }

// Ponto que fica parado ao estreitar; kStay = nao mexe (coisas que acompanham um personagem ou lugar)
// `text`: letra das falas e avisos (o jogo monta cada uma em 32x32, sempre no mesmo endereco)
float anchor_of(std::string_view name, bool uv, bool text, float lo, float hi, float top, float bottom) {
#ifdef PN_UN4
    // UN4 command QTE. The scroll masks, button queue, flashes and score
    // cross the generic y=335 HUD threshold during their animation. Move each
    // stack as a unit and keep both halves of the gauge on the same pivot.
    if (name == "6aca35ee671d5a6") return side(lo, hi);
    if (name == "eb31b208dfd46c85") {
        // Both end caps travel with the timer as it shrinks from full width.
        if (bottom - top <= 7.f) return 256.f;
        const float mid = (lo + hi) * .5f;
        return mid < 128.f ? 0.f : mid > 384.f ? 512.f : 256.f;
    }
    // Keep the nine-slice pause frame, selection and button hints on one canvas.
    if (name == "ca6c737ef160ceda" ||
        (recent(g_battle) && (name == "30e47d3627e30ab5" || name == "a18474e328e0b67f")))
        return 256.f;
    // Button glyphs in tutorial sentences follow the same pivot as the text.
    // The isolated continue prompt at the right edge stays at that edge.
    if ((name == "6678a5776efd7368" && lo < 475.f) ||
        (recent(g_field) && name == "b36148982b97b227")) return 256.f;
    // Life upgrades move the cap past x=215. Anchor all pieces of the atlas.
    if (name == kFieldFrame && bottom <= 100.f) return 0.f;
#endif
    if (name_bar(name)) return 0.0f;
    if (text) return recent(g_talk) && hi <= 256.0f && top >= 300.0f && bottom <= 372.0f ? 0.0f : 256.0f;  // 0 = nome de quem fala
    if (recent(g_battle)) {
        if (name == kTimer) return 256.0f;
        if (any_of(name, kCombo)) return side(lo, hi);
        if (any_of(name, kSpecial) && (top >= 420.0f || (lo >= 145.0f && hi <= 367.0f))) return 256.0f;
        if (any_of(name, kSpecial) || any_of(name, kSpecialSides)) return side(lo, hi);
        if (bottom <= 115.0f || top >= 335.0f) return side(lo, hi);
        return kStay;
    }
    if (recent(g_field) && any_of(name, kFieldCombo)) return 512.0f;
    if (!uv) return kStay;
    if (recent(g_field)) {
        if (hi <= 215.0f && bottom <= 165.0f) return 0.0f;                      // retratos
        if (name == kFightFrame || name == kPartnerFrame || name == kPartnerFace) return 0.0f;  // combate na aventura: vida e ajudante
        if (name == kMapMarks || (lo >= 350.0f && hi - lo >= 90.0f && bottom <= 280.0f)) return 512.0f;  // mapa
        if (lo >= 190.0f && top >= 400.0f) return 512.0f;                       // "Botao START"
        return kStay;                                                           // placas, "Falar"...
    }
    if (recent(g_talk)) {
        if (lo >= 440.0f) return 512.0f;                                        // botao de avancar
    }
    return 256.0f;
}

struct Seen { float x0 = 1e9f, y0 = 1e9f, x1 = -1e9f, y1 = -1e9f; int n = 0; };
std::map<std::string, Seen> g_log;
bool g_record = false, g_replay = false;
float g_replay_y0 = 0.0f, g_replay_y1 = 0.0f;
std::vector<Layer> g_layers;
#ifdef PN_UN4
// Fundo das caixas de fala e das barras de cinema da aventura (textura 0x3950, 128x64: 26 linhas pretas e o resto transparente).
const char *const kTopBar = "56f6836987a223a";
#endif
}

void set_enabled(bool on) { g_on.store(on); if (!on) ps2::set_menu_layout(false); }
bool enabled() { return g_on.load(std::memory_order_relaxed) && (ps2::wide_presentation() || (ps2::wide_menu() && !ps2::legacy_menu_art())); }

namespace {
// Linhas de velocidade: dois paineis chapados (mesma distancia em todos os cantos) com a textura "line46" do jogo
bool speed_lines(const State &s, const Context &c, std::uint64_t prim, const Vertex *v, int count) {
    if (count != 3 || (prim & 0x20u) || !(prim & 0x40u)) return false;
    const float near_q = v[0].q * 0.001f;
    if (!(std::fabs(v[0].q - v[1].q) <= near_q && std::fabs(v[0].q - v[2].q) <= near_q)) return false;
    const auto [lo, hi] = std::minmax({v[0].x, v[1].x, v[2].x});
    if (hi - lo < 150u * 16u) return false;
    const std::string *name = pn_hd::cached_name(c.tex0, s.texa, c.clamp);
    return name && name->rfind("944355866120ce1b-", 0) == 0;
}
}

const Vertex *adjust(const State &s, const Vertex *v, int count, Vertex (&copy)[3]) {
    static const bool log = std::getenv("PN_HUD_LOG") != nullptr;
    g_record = g_replay = false;
    const std::uint64_t prim = (s.prmodecont & 1u) ? s.prim : ((s.prim & 7u) | (s.prmode & ~7ull));
    const Context &c = s.ctx[(prim >> 9) & 1u];
    const std::uint32_t fbp = static_cast<std::uint32_t>(c.frame) & 0x1FFu;
#ifdef PN_UN4
    if (ps2::wide_menu()) {
        g_scene = g_started = false;
        return fbp == 0 ? un4_menu::adjust(c, prim & 2047, v, count, copy) : v;
    }
#endif
    if (fbp != 0) {
        if (fbp == 0x70) {
            if (log && !g_log.empty()) {
                for (const auto &[k, b] : g_log) std::fprintf(stderr, "[hud] q%llu %s %.0f,%.0f-%.0f,%.0f n%d\n", static_cast<unsigned long long>(frame_count()), k.c_str(), b.x0, b.y0, b.x1, b.y1, b.n);
                g_log.clear();
            }
            if (g_scene) ++g_frame;
            g_scene = g_started = false;  // copia para a tela: comeca outro quadro
            g_layers.clear();
        }
        return v;
    }
    const bool textured = prim & 0x10u, uv = prim & 0x100u;
    if (textured && !uv && ((c.tex0 & 0x3FFFFFFFFull) == 0x220013C00ull || speed_lines(s, c, prim, v, count))) {
        // Copia da tela inteira desenhada como uma malha 3D (tela que congela e quebra) e linhas de velocidade dos golpes:
        // o ajuste de 16:9 da camera tambem as encolhe, e sobra uma borda dos lados. Voltam a cobrir a tela toda.
        const float center = static_cast<float>(static_cast<std::uint32_t>(c.xyoffset) & 0xFFFFu) + 256.0f * 16.0f;
        for (int i = 0; i < count; ++i) {
            copy[i] = v[i];
            copy[i].x = static_cast<std::uint32_t>(std::clamp(center + (static_cast<float>(v[i].x) - center) / 0.75f + 0.5f, 0.0f, 65535.0f));
        }
        return copy;
    }
    if (textured && (c.tex0 & 0x3FFFu) == 0x3800u && uv) {
        g_scene = true;
        g_started = false;  // a foto do jutsu vem entre dois brilhos: depois dela ainda e a luta, nao a interface
        return v;
    }
    if (!g_scene) return v;
    const std::uint32_t ofx = static_cast<std::uint32_t>(c.xyoffset) & 0xFFFFu;
    float x[3], lo = 1e9f, hi = -1e9f;
    for (int i = 0; i < count; ++i) {
        x[i] = (static_cast<float>(v[i].x) - static_cast<float>(ofx)) / 16.0f;
        lo = std::min(lo, x[i]);
        hi = std::max(hi, x[i]);
    }
    // borda da foto do jutsu: recortada numa faixa da tela. Fica no lugar, como a foto
    if (!g_started && recent(g_battle) && ((c.scissor >> 48) & 0x7FFu) - ((c.scissor >> 32) & 0x7FFu) < 400u) return v;
    if (uv && textured) g_started = true;
    float top = 1e9f, bottom = -1e9f;
    const float ofy = static_cast<float>((c.xyoffset >> 32) & 0xFFFFu);
    for (int i = 0; i < count; ++i) {
        const float y = (static_cast<float>(v[i].y) - ofy) / 16.0f;
        top = std::min(top, y);
        bottom = std::max(bottom, y);
    }
    static const bool dbg = std::getenv("PN_HUD_DBG") != nullptr;
    const bool full_width = lo <= 0.5f && hi >= 511.0f;
#ifdef PN_UN4
    const bool top_band = full_width && uv && textured && top <= 0.5f && bottom > 0.f;
#else
    const bool top_band = false;
#endif
    if (!dbg && (!g_started || (full_width && !top_band))) return v;
    std::string_view name;
    if (textured)
        if (const auto *n = pn_hd::cached_name(c.tex0, s.texa, c.clamp))
            name = std::string_view(*n).substr(0, n->find('-'));
    if (dbg && g_scene && (lo <= 0.5f && hi >= 511.0f))
        std::fprintf(stderr, "[huddbg] q%llu %.*s p%03llx t%016llx uv%d %.1f,%.1f-%.1f,%.1f started%d sc%04llx,%04llx-%04llx,%04llx fbp%03x\n", (unsigned long long)frame_count(), name.empty() ? 1 : int(name.size()), name.empty() ? "-" : name.data(), (unsigned long long)(prim & 0x7FFu), (unsigned long long)c.tex0, (int)uv, lo, top, hi, bottom, (int)g_started,
            (unsigned long long)((c.scissor >> 0) & 0x7FFu), (unsigned long long)((c.scissor >> 16) & 0x7FFu), (unsigned long long)((c.scissor >> 32) & 0x7FFu), (unsigned long long)((c.scissor >> 48) & 0x7FFu), fbp);
    static const int dbgq = std::getenv("PN_HUD_DBG_Q") ? std::atoi(std::getenv("PN_HUD_DBG_Q")) : -1;
    if (dbg && dbgq >= 0 && static_cast<long long>(frame_count()) == dbgq)
        std::fprintf(stderr, "[hudall] q%llu %.*s p%03llx t%016llx uv%d tex%d %.1f,%.1f-%.1f,%.1f rgba=%02x%02x%02x%02x sc%04llx,%04llx-%04llx,%04llx alpha%016llx test%016llx\n", (unsigned long long)frame_count(), name.empty() ? 1 : int(name.size()), name.empty() ? "-" : name.data(), (unsigned long long)(prim & 0x7FFu), (unsigned long long)c.tex0, (int)uv, (int)textured, lo, top, hi, bottom, v[0].r, v[0].g, v[0].b, v[0].a,
            (unsigned long long)((c.scissor >> 0) & 0x7FFu), (unsigned long long)((c.scissor >> 16) & 0x7FFu), (unsigned long long)((c.scissor >> 32) & 0x7FFu), (unsigned long long)((c.scissor >> 48) & 0x7FFu), (unsigned long long)c.alpha, (unsigned long long)c.test);
#ifdef PN_UN4
    // Barra de cinema que desce por cima do retrato: a interface e desenhada de novo depois dela.
    static const bool noreplay = std::getenv("PN_HUD_NOREPLAY") != nullptr;
    if (!noreplay && g_started && top_band && name == kTopBar) {
        // Barra de cinema que entra pela borda superior. A textura 128x64 tem 24 linhas pretas (o resto e transparente);
        // caixas de dialogo e paineis no meio da tela nao entram.
        const float band_y0 = std::max(0.0f, top);
        const float vis_bottom = top + (bottom - top) * (24.0f / 64.0f);
        if (vis_bottom > band_y0) {
            for (const auto &l : g_layers)
                if (l.x1 > lo && l.x0 < hi && l.y1 > band_y0 && l.y0 < vis_bottom) { g_replay = true; break; }
            if (g_replay) { g_replay_y0 = band_y0; g_replay_y1 = vis_bottom; }
            if (std::getenv("PN_HUD_DBG_REPLAY")) std::fprintf(stderr, "[replay-trig] q%llu %.*s %.1f,%.1f-%.1f,%.1f band %.1f..%.1f replay %d layers %zu\n", (unsigned long long)frame_count(), int(name.size()), name.data(), lo, top, hi, bottom, band_y0, vis_bottom, (int)g_replay, g_layers.size());
        }
    }
#endif
    if (!g_started || full_width) return v;  // cenario, ou fundo de tela inteira
    const bool text = textured && (c.tex0 & 0x3FFFu) == 0x3310u && ((c.tex0 >> 20) & 0x3FFFu) == 0x1554u;  // T4, 32x32
    if (name == kBattleFrame) g_battle = g_frame;
    else if (name == kFieldFrame || name == kFightFrame) g_field = g_frame;
    else if (name_bar(name)) g_talk = g_frame;
    if (log) {
        char tag[96];
        std::snprintf(tag, sizeof tag, "%.*s p%03llx t%016llx", name.empty() ? 1 : int(name.size()), name.empty() ? "-" : name.data(), static_cast<unsigned long long>(prim & 0x7FFu), static_cast<unsigned long long>(c.tex0));
        std::string key = tag;
        if (const char *one = std::getenv("PN_HUD_UM"); one && name == one) {
            char at[64];
            std::snprintf(at, sizeof at, " #%.0f,%.0f-%.0f,%.0f", lo, top, hi, bottom);
            key += at;
        }
        Seen &b = g_log[key];
        b.y0 = std::min(b.y0, top), b.y1 = std::max(b.y1, bottom);
        b.x0 = std::min(b.x0, lo), b.x1 = std::max(b.x1, hi);
        ++b.n;
    }
    if (textured && !uv && recent(g_battle) && (any_of(name, kCombo) || (top >= 335.0f && any_of(name, kRing)))) {
        for (int i = 0; i < count; ++i) x[i] = 256.0f + (x[i] - 256.0f) / 0.75f;
        lo = 256.0f + (lo - 256.0f) / 0.75f;
        hi = 256.0f + (hi - 256.0f) / 0.75f;
    }
    float anchor = anchor_of(name, uv, text, lo, hi, top, bottom);
#ifdef PN_UN4
    // The pause row and its cursor shadow use the preceding atlas without texturing.
    const auto atlas = c.tex0 & 0x3fffu;
    if (!textured && recent(g_battle) && (prim & 0x7ffu) == 0x44 &&
        (atlas == 0x3852 || atlas == 0x3c00))
        anchor = 256.f;
#endif
    const bool want_layer = textured && uv && !text && !full_width && top < 120.0f && bottom > 0.0f;  // HUD do alto da tela
    if (anchor == kStay) { g_record = want_layer; return v; }
    for (int i = 0; i < count; ++i) {
        copy[i] = v[i];
        if (name_bar(name) && x[i] >= 505.0f) continue;  // faixa atras da fala: vai ate a borda da tela
        copy[i].x = static_cast<std::uint32_t>(std::max(0.0f, (anchor + (x[i] - anchor) * 0.75f) * 16.0f + static_cast<float>(ofx) + 0.5f));
    }
    g_record = want_layer;
    return copy;
}

bool last_record() { return g_record; }

void add_layer(const State &s, const Vertex *v, int count, std::uint32_t clut) {
    Layer l;
    l.state = s;
    l.count = std::min(count, 3);
    for (int i = 0; i < l.count; ++i) l.v[i] = v[i];
    l.clut = clut;
    const std::uint64_t prim = (s.prmodecont & 1u) ? s.prim : ((s.prim & 7u) | (s.prmode & ~7ull));
    const Context &c = s.ctx[(prim >> 9) & 1u];
    const float ofx = static_cast<float>(static_cast<std::uint32_t>(c.xyoffset) & 0xFFFFu);
    const float ofy = static_cast<float>(static_cast<std::uint32_t>(c.xyoffset >> 32) & 0xFFFFu);
    l.x0 = l.y0 = 1e9f;
    l.x1 = l.y1 = -1e9f;
    for (int i = 0; i < l.count; ++i) {
        const float px = (static_cast<float>(v[i].x) - ofx) / 16.0f, py = (static_cast<float>(v[i].y) - ofy) / 16.0f;
        l.x0 = std::min(l.x0, px), l.y0 = std::min(l.y0, py);
        l.x1 = std::max(l.x1, px), l.y1 = std::max(l.y1, py);
    }
    g_layers.push_back(std::move(l));
}

bool take_replay() {
    const bool r = g_replay;
    g_replay = false;
    if (r) {
        if (std::getenv("PN_HUD_DBG_REPLAY")) std::fprintf(stderr, "[replay-take] q%llu band %.1f..%.1f layers %zu\n", (unsigned long long)frame_count(), g_replay_y0, g_replay_y1, g_layers.size());
        // So as camadas que a faixa realmente cobriu, recortadas na altura visivel dela.
        std::vector<Layer> keep;
        keep.reserve(g_layers.size());
        const int y0 = static_cast<int>(std::ceil(g_replay_y0));
        const int y1 = static_cast<int>(std::ceil(g_replay_y1)) - 1;
        for (Layer l : g_layers) {
            if (l.y1 <= g_replay_y0 || l.y0 >= g_replay_y1) continue;
            const std::uint64_t prim = (l.state.prmodecont & 1u) ? l.state.prim : ((l.state.prim & 7u) | (l.state.prmode & ~7ull));
            Context &c = l.state.ctx[(prim >> 9) & 1u];
            const int sy0 = static_cast<int>((c.scissor >> 32) & 0x7FFu);
            const int sy1 = static_cast<int>((c.scissor >> 48) & 0x7FFu);
            const int ny0 = std::max(sy0, y0), ny1 = std::min(sy1, y1);
            if (ny0 > ny1) continue;
            if (std::getenv("PN_HUD_DBG_REPLAY")) std::fprintf(stderr, "  layer %.1f,%.1f-%.1f,%.1f sc %d..%d -> %d..%d\n", l.x0, l.y0, l.x1, l.y1, sy0, sy1, ny0, ny1);
            c.scissor = (c.scissor & ~((0x7FFull << 32) | (0x7FFull << 48))) | (static_cast<std::uint64_t>(ny0) << 32) | (static_cast<std::uint64_t>(ny1) << 48);
            keep.push_back(std::move(l));
        }
        g_layers.swap(keep);
    }
    return r;
}

const std::vector<Layer> &layers() { return g_layers; }
}
