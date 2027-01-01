#!/usr/bin/env bash
# Monta o kit de runtime do launcher Windows (UN4) a partir das fontes do
# Amaterasu, sem incluir nada do jogo. Roda no Linux; o kit gerado e usado
# tanto para compilar o jogo localmente no PC do jogador quanto pelo launcher.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC="${AMATERASU_SRC:-$HERE/../../amaterasu-un4}"
DEPS="${AMATERASU_DEPS:-$HERE/build/deps}"
BUILD="${KIT_CMAKE_BUILD:-$HERE/build/win-runtime}"
KIT="${KIT_OUT:-$HERE/build/kit}"
ZIG_VERSION=0.17.1
SDL_DIR="$DEPS/SDL2-2.32.10/x86_64-w64-mingw32"
WGPU_DIR="$DEPS/wgpu-win"
ZIG_LINUX="$DEPS/zig-linux/ziglang/zig"
ZIG_WIN="$DEPS/zig-win/ziglang"
WRAP="$DEPS/bin"

[ -x "$ZIG_LINUX" ] || { echo "Zig Linux ausente em $ZIG_LINUX" >&2; exit 1; }
[ -f "$ZIG_WIN/zig.exe" ] || { echo "Zig Windows ausente em $ZIG_WIN" >&2; exit 1; }
[ -d "$SDL_DIR/lib/cmake/SDL2" ] || { echo "SDL2 ausente em $SDL_DIR" >&2; exit 1; }
[ -d "$WGPU_DIR/include" ] || { echo "wgpu-native ausente em $WGPU_DIR" >&2; exit 1; }

# 1. Configura (se necessario) e compila o motor Windows no perfil UN4 (PN_UN4).
if [ ! -f "$BUILD/build.ninja" ]; then
  mkdir -p "$BUILD/ps2gen/games/un4/generated"
  printf '// marcador de configuracao do perfil UN4\n' > "$BUILD/ps2gen/games/un4/generated/placeholder.cpp"
  "$ZIG_LINUX" version >/dev/null
  wrap="$WRAP"
  mkdir -p "$wrap"
  printf '#!/bin/sh\nexec "%s" cc -target x86_64-windows-gnu "$@"\n' "$ZIG_LINUX" > "$wrap/cc"
  printf '#!/bin/sh\nexec "%s" c++ -target x86_64-windows-gnu "$@"\n' "$ZIG_LINUX" > "$wrap/c++"
  printf '#!/bin/sh\nexec "%s" ar "$@"\n' "$ZIG_LINUX" > "$wrap/ar"
  printf '#!/bin/sh\nexec "%s" ranlib "$@"\n' "$ZIG_LINUX" > "$wrap/ranlib"
  printf '#!/bin/sh\nexec llvm-windres --target=pe-x86-64 "$@"\n' > "$wrap/x86_64-w64-mingw32-windres"
  chmod +x "$wrap"/*
  cmake -S "$SRC" -B "$BUILD" -G Ninja \
    -DCMAKE_BUILD_TYPE=Release -DCMAKE_SYSTEM_NAME=Windows -DCMAKE_SYSTEM_PROCESSOR=x86_64 \
    -DCMAKE_C_COMPILER="$wrap/cc" -DCMAKE_CXX_COMPILER="$wrap/c++" \
    -DCMAKE_AR="$wrap/ar" -DCMAKE_RANLIB="$wrap/ranlib" \
    -DCMAKE_RC_COMPILER="$wrap/x86_64-w64-mingw32-windres" \
    -DPS2_WGPU_DIR="$WGPU_DIR" -DSDL2_DIR="$SDL_DIR/lib/cmake/SDL2" \
    -DPS2_HOST_OBJECTS=ON -DPS2_GENERATED="$BUILD/ps2gen/games/un4/generated" >/dev/null
fi
ninja -C "$BUILD" ps2runtime ps2host eerecomp vurecomp

# 2. Junta o kit limpo.
rm -rf "$KIT"
mkdir -p "$KIT"/{bin,motor/lib,motor/obj,motor/sistema,motor/include,compiler/lib,dll,licences,beta}
cp "$BUILD/eerecomp.exe" "$BUILD/vurecomp.exe" "$KIT/bin/"
cp "$BUILD/libps2runtime.a" "$SDL_DIR/lib/libSDL2.dll.a" "$WGPU_DIR/lib/libwgpu_native.dll.a" "$KIT/motor/lib/"
cp "$SDL_DIR/bin/SDL2.dll" "$WGPU_DIR/lib/wgpu_native.dll" "$KIT/dll/"
cp -r "$SRC/runtime/include/." "$KIT/motor/include/"

# Objetos do host (main, janela, menu, ImGui, recurso). Mesmos objetos que o
# CMake ligaria ao ps2run; sao independentes do jogo.
find "$BUILD/CMakeFiles/ps2host.dir" -type f \( -name '*.obj' -o -name '*.res' \) | sort | while read -r obj; do
  base="$(basename "$obj")"
  case "$base" in
    *.res) cp "$obj" "$KIT/motor/obj/${base%.res}.o" ;;
    *)     cp "$obj" "$KIT/motor/obj/${base%.obj}.o" ;;
  esac
done

# 3. Bibliotecas do sistema (crt, libc++, libunwind, import libs do Windows)
# extraidas da linha de ligacao do proprio Zig, como em pacote_windows.sh.
mkdir -p "$KIT/build-vazio" "$HERE/build/zig-cache" "$HERE/build/zig-local-cache"
printf 'int main() { return 0; }\n' > "$KIT/build-vazio/v.cpp"
ZIG_GLOBAL_CACHE_DIR="$HERE/build/zig-cache" ZIG_LOCAL_CACHE_DIR="$HERE/build/zig-local-cache" \
  "$ZIG_LINUX" c++ -target x86_64-windows-gnu -O3 -mwindows -v "$KIT/build-vazio/v.cpp" -o "$KIT/build-vazio/v.exe" \
  -lkernel32 -luser32 -lgdi32 -lwinspool -lshell32 -lole32 -loleaut32 -luuid -lcomdlg32 -ladvapi32 -lwinmm -limm32 -lsetupapi -lversion 2>&1 \
  | grep '^lld-link ' | tr ' ' '\n' | grep -E '/o/[0-9a-f]+/.*\.(lib|a|obj)$' | grep -v '/v\.obj$' | sort -u | while read -r lib; do
      cp "$lib" "$KIT/motor/sistema/"
    done
[ -f "$KIT/motor/sistema/crt2.obj" ] || { echo "nao encontrei crt2.obj nas bibliotecas do Zig" >&2; exit 1; }
rm -rf "$KIT/build-vazio"

# 4. Subsistema minimo do compilador Zig para Windows (o mesmo esquema do Montador).
z="$ZIG_WIN"
cp "$z/zig.exe" "$z/LICENSE" "$KIT/compiler/"
cp -r "$z/lib/include" "$KIT/compiler/lib/"
mkdir -p "$KIT/compiler/lib/libc/include"
cp -r "$z/lib/libc/include/any-windows-any" "$KIT/compiler/lib/libc/include/"
for l in libcxx libcxxabi libunwind; do
  mkdir -p "$KIT/compiler/lib/$l"
  cp -r "$z/lib/$l/include" "$z/lib/$l/LICENSE.TXT" "$KIT/compiler/lib/$l/"
done
cp "$z/lib/libc/mingw/COPYING" "$KIT/licences/LICENSE_mingw_w64.txt"
cp "$z/LICENSE" "$KIT/licences/LICENSE_zig.txt"
cp "$SRC/LICENSE" "$KIT/licences/LICENSE_PS2_Web_Recomp.txt"
cp "$SRC/third_party/imgui/LICENSE.txt" "$KIT/licences/LICENSE_Dear_ImGui.txt"
cp "$SRC/third_party/xxhash/LICENSE" "$KIT/licences/LICENSE_xxHash.txt"
cp "$SRC/third_party/smaa/LICENSE.txt" "$KIT/licences/LICENSE_SMAA.txt"
[ -f "$SRC/montador/licencas/LICENSE_SDL2.txt" ] && cp "$SRC/montador/licencas/"*.txt "$KIT/licences/" 2>/dev/null || true
[ -f "$SDL_DIR/../LICENSE.txt" ] && cp "$SDL_DIR/../LICENSE.txt" "$KIT/licences/LICENSE_SDL2.txt" || true

cat > "$KIT/beta/LEIA-ME.txt" <<'EOF'
Ponto de integracao do modo "60 FPS reais (Beta)".

O executavel experimental (ps2run_beta60.exe ou ps2run.exe) entregue pelo
Codex deve ser colocado aqui (runtime\beta\ps2run_beta60.exe) ou na pasta de
dados do usuario (Beta\ps2run_beta60.exe). O launcher o inicia com --ntsc e
PN_QUADROS=0, usando os mesmos argumentos de disco, cartao e mods do modo
original. Sem esse arquivo, o modo permanece indisponivel e desativado.
EOF

# 5. Manifesto e versao do kit (usados para invalidar cache de objetos).
python3 - "$KIT" <<'PY'
import hashlib, json, sys
from datetime import datetime, timezone
from pathlib import Path
kit = Path(sys.argv[1])
files = {}
for path in sorted(p for p in kit.rglob('*') if p.is_file()):
    if path.name == 'VERSION.json':
        continue
    h = hashlib.sha256()
    with path.open('rb') as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    files[path.relative_to(kit).as_posix()] = {'bytes': path.stat().st_size, 'sha256': h.hexdigest()}
signature_src = '\n'.join(f"{name}:{info['sha256']}" for name, info in sorted(files.items())
                          if not name.startswith('beta/')).encode()
info = {
    'schema': 1,
    'kit_version': 'un4-win-kit-2026.12.30-1',
    'runtime_version': '0.17.1',
    'built_at_utc': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
    'signature': hashlib.sha256(signature_src).hexdigest(),
    'file_count': len(files),
    'files': files,
}
(kit / 'VERSION.json').write_text(json.dumps(info, indent=2, ensure_ascii=False) + '\n', encoding='utf8')
print('kit files:', len(files), 'signature:', info['signature'])
PY
du -sh "$KIT"
echo "Kit pronto em $KIT"
