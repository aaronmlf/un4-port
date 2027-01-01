"""Seleção de mods e mapa virtual de setores para o UN4."""
from collections import defaultdict
from hashlib import file_digest
import json
from pathlib import Path
import struct
from uuid import uuid4

from preparar import BASE, DISC, SERIAL
from un4_media.afs import AfsArchive
from un4_media.iso import SECTOR
from un4_media.sony import SndDataArchive, references

MODS = BASE / "Mods/un4"
ELF = SERIAL["un4"]
SONY = "DATA/SNDDATA.BIN"
AFS_FILES = ("DATA/PLVOICE.AFS", "DATA/RPGVOICE.AFS", "DATA/SOUND.AFS", "DATA/STREAM.AFS")


def digest(path):
    with path.open("rb") as file:
        return file_digest(file, "sha256").hexdigest()


def save_json(path, data):
    temp = path.with_suffix("." + uuid4().hex + ".tmp")
    temp.write_text(json.dumps(data, indent=2), encoding="utf8")
    temp.replace(path)


def afs_index(data, name, prefix=(), base=0):
    bank = AfsArchive(data)
    for item in bank.entries:
        if not item.size:
            continue
        blob = bank.payload(item.index)
        pos = base + item.offset
        key = prefix + (item.index,)
        if blob[:4] == b"AFS\0":
            yield from afs_index(blob, name, key, pos)
        elif blob[:2] == b"\x80\0":
            yield pos, item.size, name + ":" + ".".join(map(str, key))


def category(key):
    if key in (*AFS_FILES, SONY, ELF):
        return "voices"
    return "scenes" if key.startswith("PSS/") else "texts"


def select(image, folders, enabled):
    files, conflicts, owners, hashes = {}, [], {}, {}
    for folder in folders:
        folder = Path(folder).resolve()
        meta = json.loads((folder / "mod.json").read_text(encoding="utf8"))
        if meta["version"] != 1 or meta["base"] != DISC["un4"]:
            raise ValueError(f"Mod de outra versão: {folder.name}")
        if (ELF in meta["files"]) != (SONY in meta["files"]):
            raise ValueError("O banco Sony precisa da tabela correspondente")
        for key, info in meta["files"].items():
            if category(key) not in enabled:
                continue
            if key not in (*AFS_FILES, SONY, ELF, "DATA/DATAE.CVM", "DATA/DATAF.CVM",
                           "PRG/TEXTENG.BIN", "PRG/TEXTFRN.BIN") and not (key.startswith("PSS/") and key.endswith(".PSS")):
                raise ValueError(f"Recurso não permitido {key}")
            file = (folder / meta["revision"] / key).resolve()
            if key not in image.entries:
                raise ValueError(f"O disco selecionado não contém {key}. Confira se é o UN4 Europa.")
            if not file.is_relative_to(folder) or not 0 < info["bytes"] < 2**32:
                raise ValueError(f"Caminho ou tamanho inválido no mod {folder.name} para {key}.")
            expected = info["bytes"]
            actual = file.stat().st_size if file.is_file() else None
            if actual != expected:
                reason = "Arquivo ausente" if actual is None else f"Arquivo com {actual} bytes"
                raise ValueError(
                    f"{reason}. Esperados {expected} bytes.\n{file}\n\n"
                    "Extraia o ZIP inteiro em uma pasta nova. Em Dublagem e mods, "
                    "desative a cópia antiga e adicione a pasta que contém mod.json."
                )
            if key in files:
                conflicts.append(f"{key} • {folder.name} substitui {owners[key]}")
            files[key] = file
            owners[key] = folder.name
            hashes[key] = info["sha256"]
    for key, file in files.items():
        if digest(file) != hashes[key]:
            raise ValueError(f"Integridade inválida em {file}. Extraia novamente o ZIP completo ou desative esse mod.")
    if ELF in files:
        # Only allow Sony table updates. The host loads the ELF before reading the disc.
        orig, edited = image.read(ELF), files[ELF].read_bytes()
        refs = references(SndDataArchive(files[SONY].read_bytes()), edited)
        masked = bytearray(edited)
        for ref in refs:
            masked[ref.position:ref.position+12] = orig[ref.position:ref.position+12]
        if masked != orig:
            raise ValueError("O executável contém alterações fora da tabela Sony")
    return files, conflicts


def mount(image, files, directory, trace=False):
    """Overlay ISO9660 directory sectors and files. Growth uses virtual space only."""
    directory.mkdir(exist_ok=True, parents=True)
    blocks, mapping, ids = {}, [], []
    tail = image.size // SECTOR
    def block(n):
        if n not in blocks:
            with image.path.open("rb") as f:
                f.seek(n * SECTOR)
                blocks[n] = bytearray(f.read(SECTOR))
        return blocks[n]
    for name, entry in image.entries.items():
        start, size = entry.extent, entry.size
        if name in files:
            file = files[name]
            size = file.stat().st_size
            if size > ((entry.size + SECTOR - 1) // SECTOR) * SECTOR:
                start = tail
                tail += (size + SECTOR - 1) // SECTOR
            sector, off = divmod(entry.record_offset, SECTOR)
            for pos, value in ((off + 2, start), (off + 10, size)):
                block(sector)[pos:pos+8] = struct.pack("<I", value) + struct.pack(">I", value)
            mapping.append((start, size, file))
        if trace and name in AFS_FILES:
            data = files[name].read_bytes() if name in files else image.read(name)
            ids.extend((start + off // SECTOR, start + (off + length - 1) // SECTOR, ident)
                       for off, length, ident in afs_index(data, Path(name).stem))
    if tail != image.size // SECTOR:
        block(16)[80:88] = struct.pack("<I", tail) + struct.pack(">I", tail)
    for n, data in blocks.items():
        file = directory / f"{n}.sector"
        file.write_bytes(data)
        mapping.append((n, SECTOR, file))
    if trace:
        save_json(directory / "falas.json", sorted(ids))
    index = directory / "disco.map"
    with index.open("w", encoding="utf8", newline="\n") as f:
        for sector, size, file in sorted(mapping):
            if any(c in str(file) for c in "\r\n"):
                raise ValueError("Caminho inválido")
            f.write(f"{sector} {size} {file.resolve()}\n")
    return index
