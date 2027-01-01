"""Monta localmente o perfil do disco europeu com ferramentas do Amaterasu."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import zlib

from un4_media.iso import IsoImage

BASE = Path(__file__).resolve().parent
ROOT = BASE / "amaterasu-un4"

SERIAL = {"un4": "SLES_554.81", "un5": "SLES_556.05"}
DISC = {"un4": "1d827a2796dd4c9a9ee1c1d79fef83a46171158daf27aad53f997d2a52ac20f3",
        "un5": "2e1b9a885f4e94e6b8c4204f139c53abd568fe49d6521d4d8921fe9460c07bff"}
EXE = ".exe" if os.name == "nt" else ""
TOOL = ROOT / "build/tools"


def verify(game, path):
    image = IsoImage(path)
    if SERIAL[game] not in image.entries:
        raise ValueError(f"Selecione o disco europeu {SERIAL[game]}")
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != DISC[game]:
            raise ValueError("Esta imagem difere do disco europeu testado. Selecione a ISO original.")
    return image


def recipe(elf, directory):
    for line in (ROOT / "montador/vu1_receita.txt").read_text().splitlines():
        if not line or line.startswith("#"):
            continue
        name, *pieces, digest = line.split()
        data = bytearray(16384)
        for piece in pieces:
            offset, source, size = (int(x, 16) for x in piece.split(":"))
            data[offset:offset+size] = elf[source:source+size]
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"VU1 inválido {name}")
        (directory / name).write_bytes(data)


def run(*cmd):
    subprocess.run(cmd, cwd=ROOT, check=True)


def prepare(game, path):
    path = path.resolve()
    image = verify(game, path)
    d = ROOT / "games" / game
    build = ROOT / "build" / ("native-" + game)
    for folder in ("disc", "generated", "overlays", "vu1"):
        (d / folder).mkdir(exist_ok=True, parents=True)
    compiler = shutil.which("clang++")
    if not compiler:
        raise RuntimeError("Instale clang++, CMake e Ninja.")
    config = ["-G", "Ninja", "-DCMAKE_BUILD_TYPE=Release", "-DCMAKE_CXX_COMPILER=" + compiler]
    if not (TOOL / ("eerecomp" + EXE)).exists():
        run("cmake", "-S", ".", "-B", TOOL, *config)
        run("ninja", "-C", TOOL, "eerecomp", "vurecomp")
    elf = d / "disc" / SERIAL[game]
    elf.write_bytes(image.read(SERIAL[game]))
    entries = d / "entries.txt"
    hooks = []
    if game == "un5":
        for stem, crc in (("ADV", 0x7AA46D27), ("BTL", 0xF68554B6), ("ETC", 0x8368B262)):
            data = image.read(f"PRG/{stem}.BIN")
            if zlib.crc32(data) != crc:
                raise ValueError(stem)
            (d / "overlays" / f"006C6D00_{crc:08X}.bin").write_bytes(data)
        recipe(elf.read_bytes(), d / "vu1")
        for addr in "17D140:5 17D258:4 189640:5 18AF00:5 18B0C0:5 18B1B0:5 18B7F0:5 18C340:5 18CA40:5 18CAE0:5 1E9D20:64 7CE380:65 1943EC:66".split():
            hooks.extend(["--text-hook", addr])
    else:
        for stem in ("RPG", "BATTLE", "HOME", "TEXTENG", "TEXTFRN"):
            base = "00889A80" if stem.startswith("TEXT") else "006D7180"
            (d / "overlays" / f"{base}_{stem}.bin").write_bytes(image.read(f"PRG/{stem}.BIN"))
        if not entries.exists():
            entries.write_text("5f3320\n")
    entries.touch(exist_ok=True)
    run(TOOL / ("eerecomp" + EXE), elf, "--entries", entries, "--overlays", d / "overlays",
        *hooks, "--out", d / "generated")
    run(TOOL / ("vurecomp" + EXE), d / "vu1", d / "generated")
    run("cmake", "-S", ".", "-B", build, *config, f"-DPS2_GENERATED={d / 'generated'}", "-DPS2_GAME_FLAGS=-O1")
    run("ninja", "-j6", "-C", build, "ps2run")
    temp = d / "origem.tmp"
    temp.write_text(json.dumps({"iso": str(path), "sha256": DISC[game], "mtime": path.stat().st_mtime_ns}))
    temp.replace(d / "origem.json")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("jogo", choices=SERIAL)
    cli.add_argument("iso", type=Path)
    args = cli.parse_args()
    prepare(args.jogo, args.iso)
