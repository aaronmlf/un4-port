"""Leitura de entradas dos bancos CRI AFS."""

from __future__ import annotations

from dataclasses import dataclass
import struct


@dataclass(frozen=True)
class AfsEntry:
    index: int
    name: str
    offset: int
    size: int


class AfsArchive:
    def __init__(self, data: bytes | memoryview):
        self.data = memoryview(data)
        if len(self.data) < 16 or self.data[:4].tobytes() != b"AFS\0":
            raise ValueError("Assinatura AFS inválida")
        count = struct.unpack_from("<I", self.data, 4)[0]
        if count > 100000 or 8 + (count + 1) * 8 > len(self.data):
            raise ValueError("Índice AFS inválido")
        names_at, names_size = struct.unpack_from("<II", self.data, 8 + count * 8)
        has_names = names_at and names_size >= count * 48 and names_at + names_size <= len(self.data)
        self.name_table = self.data[names_at:names_at + names_size].tobytes() if has_names else None
        self.entries = []
        for index in range(count):
            offset, size = struct.unpack_from("<II", self.data, 8 + index * 8)
            if offset + size > len(self.data):
                raise ValueError(f"Entrada AFS {index} fora dos limites")
            name = ""
            if has_names:
                name = self.name_table[index * 48:index * 48 + 32].split(b"\0", 1)[0].decode("shift_jis", "replace")
            self.entries.append(AfsEntry(index, name, offset, size))

    def payload(self, index: int) -> memoryview:
        entry = self.entries[index]
        return self.data[entry.offset:entry.offset + entry.size]
