"""Iniciar o UN4 ou UN5 com cartão e configurações próprios."""
import argparse
from contextlib import contextmanager
from datetime import datetime
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from preparar import BASE, ROOT, DISC, SERIAL, EXE, IsoImage, verify
from mods import MODS, ELF, mount, select, save_json


@contextmanager
def locked(directory):
    directory.mkdir(exist_ok=True, parents=True)
    with (directory / "sessao.lock").open("a+b") as f:
        try:
            if os.name == "nt":
                import msvcrt
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as e:
            raise RuntimeError("Este perfil já está em uso") from e
        yield


def source(game):
    folder = ROOT / "games" / game
    meta = folder / "origem.json"
    info = json.loads(meta.read_text()) if meta.exists() else {}
    path = Path(info["iso"]) if info else folder / "disc.iso"
    path = path.resolve(strict=True)
    stamp = path.stat().st_mtime_ns
    if info.get("sha256") != DISC[game] or info.get("mtime") != stamp or info.get("iso") != str(path):
        image = verify(game, path)
        save_json(meta, {"iso": str(path), "sha256": DISC[game], "mtime": stamp})
    else:
        image = IsoImage(path)
    if image.read(SERIAL[game]) != (folder / "disc" / SERIAL[game]).read_bytes():
        raise ValueError("O executável de base não corresponde ao disco. Prepare o perfil novamente.")
    return image


def config(directory, args):
    ini = directory / "config.ini"
    values = {}
    if ini.exists():
        for line in ini.read_text(encoding="utf8").splitlines():
            key, sep, value = line.partition("=")
            if sep:
                values[key] = value
    for key, val in dict(modo_tela=0, idioma=1, volume=60, resolucao_interna=1, ritmo_60hz=0,
                         tela_16x9=0, discord=0, avisar_versao=0, ajuste_automatico=0).items():
        values.setdefault(key, val)
    if args.qualidade:
        q = ("original", "equilibrado", "ultra").index(args.qualidade)
        values.update(resolucao_interna=(1, 2, 4)[q], suavizacao=q, sombras_definidas=int(q>0),
                      brilho_golpes=(0, 15, 35)[q], luz_contorno=(0, 5, 20)[q])
    if args.escala:
        values["resolucao_interna"] = args.escala
    if args.fluidez is not None:
        values["quadros_tela"] = {0: 0, 60: 3, 120: 1, 144: 2}[args.fluidez]
    if args.texturas:
        values["texturas_hd"] = 1
    if args.teste:
        values.update(janela_altura=480, volume=10)
    temp = ini.with_suffix(".new")
    temp.write_text("".join(f"{key}={v}\n" for key,v in values.items()), encoding="utf8")
    temp.replace(ini)
    return values


def validate_options(args, folder):
    if args.cada < 0:
        raise ValueError("Use --cada 0 para desligar as capturas ou indique um intervalo positivo.")
    if args.jogo != "un4" and (args.rastrear or args.fluidez == 60):
        raise ValueError("O rastreio de falas e o alvo de 60 interpolados são exclusivos do UN4.")
    if args.medir and (not args.teste or args.jogo != "un4" or args.fluidez):
        raise ValueError("A medição requer --teste no UN4 sem interpolação.")
    if args.experimento and (args.medir != 60 or not args.estado or args.amplo or args.mod
            or args.estado.resolve() != (folder / "testes/combate/fim.state").resolve()):
        raise ValueError("Use --teste com --medir 60 e testes/combate/fim.state sem mods ou câmera ampla.")


def run(args):
    game = args.jogo
    runtime = ROOT / "build" / ("native-" + game) / ("ps2run" + EXE)
    if not runtime.is_file():
        raise ValueError("Prepare primeiro o disco europeu na biblioteca.")
    folder = ROOT / "games" / game
    validate_options(args, folder)
    profile = BASE / ("Jogador_" + game.upper())
    if args.teste:
        if not args.teste.replace("_", "").isalnum() or args.quadros < 1:
            raise ValueError("Informe um nome de teste novo e uma quantidade positiva de quadros.")
        profile = folder / "validacao" / args.teste
        profile.mkdir(parents=True)
    with locked(profile):
        image = source(game)
        logdir = profile / "logs"
        logdir.mkdir(exist_ok=True)
        card = profile / "save" / (game + ".ps2")
        card.parent.mkdir(exist_ok=True)
        env = dict(os.environ, PS2_GS="gpu", PN_COLECAO="1", PS2_INTERP="1")
        for name in ("PS2_GPU_FALLBACK", "PS2_GPU_LOW_POWER", "PN_UN4_DISC_MAP", "PN_DISCO_LOG",
                     "PN_QUADROS", "PN_MEDIR_QUADROS", "PS2_SCALE", "PN_AUTO", "PS2_DUMP", "PS2_DUMP_AUDIO", "PS2_VU_RECORD"):
            env.pop(name, None)
        if args.integrada:
            env["PS2_GPU_LOW_POWER"] = "1"
        elf = folder / "disc" / SERIAL[game]
        if args.mod and game != "un4":
            raise ValueError("Os mods da demo são exclusivos do UN4")
        files = {}
        if game == "un4":
            enabled = {"voices", "texts", "scenes"} - set(args.desativar)
            files, conflicts = select(image, args.mod, enabled)
            for item in conflicts:
                print(item, flush=True)
            elf = files.get(ELF, elf)
            if args.rastrear:
                env["PN_DISCO_LOG"] = "1"
            if files or args.rastrear:
                index = mount(image, files, profile / "mapa", args.rastrear)
                if files:
                    env["PN_UN4_DISC_MAP"] = str(index)
        opts = config(profile, args)
        env["PS2_SCALE"] = str(opts["resolucao_interna"])
        if args.texturas:
            if not args.texturas.is_dir():
                raise ValueError("Pasta de texturas não encontrada")
            env["PN_TEX_HD"] = str(args.texturas.resolve())
        if args.amplo and not args.sem_hud:
            env["PN_HUD"] = "1"
        if args.sem_hud:
            env["PN_SEM_HUD"] = "1"
        cmd = [runtime, elf, "--disc", image.path, "--memcard", card, "--pal"]
        if args.amplo:
            if game != "un4":
                raise ValueError("Ajuste a tela do UN5 pelo menu F1")
            art = BASE / "Menu16x9"
            if art.is_dir():
                env.setdefault("PN_MENU_ART", str(art.resolve()))
            cmd += ["--widescreen", "--patches", BASE / "perfis/UN4-PAL-16x9.pnach"]
        if args.medir:
            env["PN_QUADROS"] = "0"
            if not args.janela:
                env["PN_MEDIR_QUADROS"] = "1"
            if args.medir == 60:
                cmd[cmd.index("--pal")] = "--ntsc"
        if args.experimento:
            probe = profile / "medicao.pnach"
            probe.write_text("patch=1,EE,008CE601,byte,01\n")
            cmd += ["--patches", probe]
        if not args.teste or args.janela:
            cmd += ["--window"]
        if args.teste:
            if args.cartao:
                shutil.copyfile(args.cartao, card)
            if args.estado:
                cmd.extend(["--load-state", args.estado.resolve()])
            cmd.extend(["--frames", str(args.quadros+2), "--save-state", f"{args.quadros}:{profile}/fim.state"])
            if not args.janela and (args.cada or args.medir):
                cmd += ["--frames-dir", profile, "--frame-every", str(args.cada)]
            for press in args.botao:
                cmd.extend(["--press", press])
            env.update(PS2_SPU2_LEVELS="1", PS2_DUMP_AUDIO=str(profile / "mix.wav"))
        elif card.exists():
            backups = profile / "backup"
            backups.mkdir(exist_ok=True)
            shutil.copyfile(card, backups / datetime.now().strftime("%Y%m%d-%H%M%S-%f.ps2"))
        log = logdir / "ultima-sessao.log"
        if log.exists():
            log.replace(logdir / "anterior.log")
        print(f"{game.upper()} • {len(files)} recursos externos • {log}", flush=True)
        with log.open("w", encoding="utf8") as out:
            print(*cmd, file=out)
            print("[colecao]", game, opts["resolucao_interna"], "x", "mods", *files, file=out, flush=True)
            result = subprocess.run(cmd, cwd=profile, env=env, stdout=out, stderr=out)
        if args.rastrear:
            trace(profile, log)
        if args.teste:
            text = log.read_text(errors="replace")
            if ("frame limit reached" not in text or not (profile / "fim.state").is_file()
                    or "cannot open disc" in text or "[imgui-error]" in text
                    or (files and "[mods] leitura" not in text)
                    or (args.janela and "[window] presenting" not in text)):
                raise RuntimeError(f"Teste incompleto. Consulte {log}")
        if result.returncode:
            raise RuntimeError(f"Falha do jogo ({result.returncode}). Consulte {log}")


def trace(profile, log):
    from bisect import bisect_right
    ids = json.loads((profile / "mapa/falas.json").read_text())
    starts = [i[0] for i in ids]
    with log.open(errors="replace") as src, (profile / "logs/leituras-afs.tsv").open("w") as out:
        print("setor\tquantidade\tpossíveis áudios (leitura não confirma reprodução)", file=out)
        for line in src:
            if line.startswith("[lido] "):
                start, length = map(int, line.split()[1:3])
                hi = bisect_right(starts, start+length-1)
                lo = max(0, bisect_right(starts, start-1)-1)
                hits = [i for _,end,i in ids[lo:hi] if end >= start]
                if hits:
                    print(start, length, ",".join(hits), sep="\t", file=out)


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("jogo", choices=SERIAL)
    p.add_argument("--integrada", action="store_true")
    p.add_argument("--mod", action="append", default=[], type=Path, help="pasta com mod.json, último prevalece por arquivo")
    p.add_argument("--desativar", action="append", default=[], choices=["voices","texts","scenes"])
    p.add_argument("--rastrear", action="store_true")
    p.add_argument("--qualidade", choices=["original","equilibrado","ultra"])
    p.add_argument("--escala", type=int, choices=range(1,6))
    p.add_argument("--fluidez", type=int, choices=[0,60,120,144])
    p.add_argument("--texturas", type=Path)
    p.add_argument("--sem-hud", action="store_true", help="desligar correção do HUD")
    p.add_argument("--amplo", action="store_true")
    p.add_argument("--experimento", action="store_true", help="somente diagnóstico de cadência, acelera a lógica")
    p.add_argument("--medir", type=int, choices=(50, 60))
    p.add_argument("--teste")
    p.add_argument("--quadros", type=int, default=2600)
    p.add_argument("--cada", type=int, default=0, help="intervalo entre capturas PPM, 0 desliga (padrão)")
    p.add_argument("--janela", action="store_true")
    p.add_argument("--botao", action="append", default=[])
    p.add_argument("--estado", type=Path)
    p.add_argument("--cartao", type=Path)
    return p


if __name__ == "__main__":
    try:
        run(parser().parse_args())
    except Exception as error:
        sys.exit(str(error))
