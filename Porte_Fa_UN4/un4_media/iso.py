"""Leitura do diretório e dos arquivos ISO9660."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import struct

SECTOR = 2048


@dataclass(frozen=True)
class IsoEntry:
    path: str
    extent: int
    size: int
    directory: bool = False
    record_offset: int | None = None


class IsoImage:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.entries: dict[str, IsoEntry] = {}
        self.size = self.path.stat().st_size
        if self.size % SECTOR:
            raise ValueError("A ISO deve conter setores completos de 2048 bytes")
        with self.path.open("rb") as handle:
            handle.seek(16 * SECTOR)
            pvd = handle.read(SECTOR)
            if pvd[1:6] != b"CD001" or pvd[0] != 1:
                raise ValueError("A imagem não contém um descritor ISO9660 válido")
            if struct.unpack_from("<H", pvd, 128)[0] != SECTOR:
                raise ValueError("Tamanho de setor ISO não suportado")
            root = self._record(pvd[156:])
            self._walk(handle, root, "", set())

    @staticmethod
    def _record(data: bytes) -> IsoEntry:
        if len(data) < 34 or data[0] < 34 or data[0] > len(data):
            raise ValueError("Registro de diretório ISO inválido")
        extent = struct.unpack_from("<I", data, 2)[0]
        size = struct.unpack_from("<I", data, 10)[0]
        if (extent != struct.unpack_from(">I", data, 6)[0]
                or size != struct.unpack_from(">I", data, 14)[0]
                or 33 + data[32] > data[0] or data[1] or data[25] & 128):
            raise ValueError("Registro ISO9660 inconsistente ou fragmentado")
        name = data[33:33 + data[32]].decode("ascii", "replace")
        name = name.split(";")[0]
        return IsoEntry(name, extent, size, bool(data[25] & 2))

    def _walk(self, handle, directory: IsoEntry, prefix: str, visited: set[int]):
        if directory.extent in visited:
            return
        visited.add(directory.extent)
        if directory.size > 32 * 1024 * 1024:
            raise ValueError("Diretório ISO grande demais")
        handle.seek(directory.extent * SECTOR)
        data = handle.read(directory.size)
        cursor = 0
        children = []
        while cursor < len(data):
            length = data[cursor]
            if not length:
                cursor = (cursor // SECTOR + 1) * SECTOR
                continue
            record = self._record(data[cursor:cursor + length])
            record_offset = directory.extent * SECTOR + cursor
            cursor += length
            if record.path in ("\x00", "\x01"):
                continue
            path = f"{prefix}/{record.path}" if prefix else record.path
            entry = IsoEntry(path, record.extent, record.size, record.directory, record_offset)
            if entry.extent * SECTOR + entry.size > self.size:
                raise ValueError(f"Arquivo fora dos limites da ISO: {path}")
            if path.upper() in self.entries:
                raise ValueError(f"Nome duplicado na ISO: {path}")
            self.entries[path.upper()] = entry
            if entry.directory:
                children.append(entry)
        for child in children:
            self._walk(handle, child, child.path, visited)

    def get(self, path: str) -> IsoEntry:
        try:
            return self.entries[path.replace("\\", "/").upper()]
        except KeyError:
            raise KeyError(f"Arquivo não encontrado na ISO: {path}") from None

    def read(self, path: str) -> bytes:
        entry = self.get(path)
        if entry.directory:
            raise IsADirectoryError(path)
        with self.path.open("rb") as handle:
            handle.seek(entry.extent * SECTOR)
            data = handle.read(entry.size)
            if len(data) != entry.size:
                raise EOFError(path)
            return data

    def extract(self, path: str, target: str | Path):
        entry = self.get(path)
        target = Path(target)
        target.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("rb") as source, target.open("wb") as dest:
            source.seek(entry.extent * SECTOR)
            remaining = entry.size
            while remaining:
                chunk = source.read(min(1024 * 1024, remaining))
                if not chunk:
                    raise EOFError(path)
                dest.write(chunk)
                remaining -= len(chunk)
