"""Leitura de SNDDATA e da tabela Sony do executável europeu do UN4."""

from __future__ import annotations

from dataclasses import dataclass
import struct

ALIGN = 2048
FRAME_BYTES = 16
FRAME_SAMPLES = 28


def _align(value: int) -> int:
    return (value + ALIGN - 1) // ALIGN * ALIGN


@dataclass(frozen=True)
class SndSample:
    bank_index: int
    index: int
    offset: int
    size: int
    sample_rate: int
    flags: int
    loop_start_frame: int | None = None
    loop_end_frame: int | None = None
    record_offset: int = 0

    @property
    def indices(self) -> tuple[int, int]:
        return (self.bank_index, self.index)

    @property
    def identifier(self) -> str:
        return f"{self.bank_index}.{self.index}"

    @property
    def samples(self) -> int:
        return self.size // FRAME_BYTES * FRAME_SAMPLES

    @property
    def channels(self) -> int:
        return 1

    @property
    def codec(self) -> str:
        return "PS-ADPCM"

    @property
    def seconds(self) -> float:
        return self.samples / self.sample_rate

    @property
    def looping(self) -> bool:
        return self.loop_end_frame is not None


@dataclass(frozen=True)
class SndBank:
    index: int
    offset: int
    hd_size: int
    bd_size: int
    samples: tuple[SndSample, ...]
    vagi_offset: int
    end: int

    @property
    def body_offset(self) -> int:
        return self.offset + _align(self.hd_size)


def _frame_metadata(payload: bytes | memoryview) -> tuple[int | None, int | None]:
    if not len(payload) or len(payload) % FRAME_BYTES:
        raise ValueError("Áudio PS-ADPCM incompleto: cada bloco precisa ter 16 bytes")
    loop_start = loop_end = None
    has_loop_body = False
    for offset in range(0, len(payload), FRAME_BYTES):
        header, flags = payload[offset], payload[offset + 1]
        if header >> 4 > 4 or header & 15 > 12 or flags > 7:
            raise ValueError(f"Bloco PS-ADPCM inválido na posição {offset}")
        # 7 é um marcador de parada silencioso, não um início de repetição.
        if flags == 7:
            continue
        if flags & 2:
            has_loop_body = True
        if flags & 4:
            if loop_start is not None:
                raise ValueError("Áudio PS-ADPCM possui mais de um início de repetição")
            loop_start = offset // FRAME_BYTES
        if flags == 3:
            if loop_end is not None:
                raise ValueError("Áudio PS-ADPCM possui mais de um fim de repetição")
            loop_end = offset // FRAME_BYTES
    if loop_end is not None and loop_start is None:
        # Sony também aceita repetir a partir do endereço inicial do sample.
        loop_start = 0
    if loop_start is not None and (loop_end is None or loop_start > loop_end):
        raise ValueError("Marcadores de repetição PS-ADPCM inconsistentes")
    if has_loop_body and loop_end is None:
        raise ValueError("Áudio PS-ADPCM repetido sem marcador final")
    return loop_start, loop_end


class SndDataArchive:
    def __init__(self, data: bytes | memoryview):
        self.data = memoryview(data)
        self.banks: list[SndBank] = []
        cursor = 0
        while cursor < len(self.data):
            bank = self._bank(cursor, len(self.banks))
            self.banks.append(bank)
            cursor = bank.end
        if not self.banks:
            raise ValueError("SNDDATA vazio")

    def _bank(self, offset: int, index: int) -> SndBank:
        data = self.data
        if offset + 80 > len(data) or bytes(data[offset:offset + 8]) != b"IECSsreV":
            raise ValueError(f"Assinatura de banco SNDDATA inválida na posição {offset}")
        if (struct.unpack_from("<I", data, offset + 8)[0] != 16
                or bytes(data[offset + 16:offset + 24]) != b"IECSdaeH"
                or struct.unpack_from("<I", data, offset + 24)[0] != 64):
            raise ValueError(f"Cabeçalho Sony HD não suportado no banco {index}")
        hd_size, bd_size = struct.unpack_from("<II", data, offset + 28)
        if hd_size < 96 or not bd_size or bd_size % FRAME_BYTES:
            raise ValueError(f"Tamanhos HD/BD inválidos no banco {index}")
        body = offset + _align(hd_size)
        end = body + _align(bd_size)
        if offset + hd_size > len(data) or end > len(data):
            raise ValueError(f"Banco SNDDATA {index} fora dos limites do arquivo")
        vagi_offset = struct.unpack_from("<I", data, offset + 48)[0]
        vagi = offset + vagi_offset
        if vagi_offset < 80 or vagi + 16 > offset + hd_size or bytes(data[vagi:vagi + 8]) != b"IECSigaV":
            raise ValueError(f"Tabela Vagi inválida no banco {index}")
        vagi_size, declared = struct.unpack_from("<II", data, vagi + 8)
        if vagi_size < 24 or vagi + vagi_size > offset + hd_size or declared > 100000:
            raise ValueError(f"Tamanho da tabela Vagi inválido no banco {index}")

        def records(count: int):
            if count < 1 or 16 + count * 4 > vagi_size:
                return None
            result = []
            for slot in range(count):
                pointer = struct.unpack_from("<I", data, vagi + 16 + slot * 4)[0]
                if pointer < 16 + count * 4 or pointer % 4 or pointer + 8 > vagi_size:
                    return None
                result.append((vagi + pointer, *struct.unpack_from("<IHH", data, vagi + pointer)))
            return result

        # Nos jogos fornecidos o campo é o último índice, e não a contagem.
        # Aceitar contagem apenas quando o ponteiro adicional não é válido.
        entries = records(declared + 1)
        if entries is None:
            entries = records(declared)
        if entries is None:
            raise ValueError(f"Ponteiros da tabela Vagi inválidos no banco {index}")
        samples = []
        for slot, (record_at, start, rate, flags) in enumerate(entries):
            finish = entries[slot + 1][1] if slot + 1 < len(entries) else bd_size
            if start % FRAME_BYTES or finish % FRAME_BYTES or not 0 <= start < finish <= bd_size or not 1000 <= rate <= 65535:
                raise ValueError(f"Sample {index}.{slot} fora dos limites ou com frequência inválida")
            loop_start, loop_end = _frame_metadata(data[body + start:body + finish])
            samples.append(SndSample(index, slot, start, finish - start, rate, flags,
                                     loop_start, loop_end, record_at - offset))
        return SndBank(index, offset, hd_size, bd_size, tuple(samples), vagi_offset, end)


@dataclass(frozen=True)
class BankReference:
    position: int
    bank_index: int
    language: str
    resource_id: int | None
    kind: str


def references(archive: SndDataArchive, executable: bytes) -> tuple[BankReference, ...]:
    """Valida a tabela Sony HD/BD do SLES_554.81."""
    common, main, count, languages, global_at, globals_count = 0x337680, 0x337690, 78, 2, 0x337DE0, 3
    if (len(executable) < global_at + globals_count * languages * 12
            or executable[:6] != b"\x7fELF\x01\x01"
            or struct.unpack_from("<H", executable, 18)[0] != 8):
        raise ValueError("O executável não contém a tabela Sony verificada para esta edição")
    by_offset = {bank.offset: bank for bank in archive.banks}
    result = []

    def add(position, language, resource_id, kind, missing=False):
        offset, hd, bd = struct.unpack_from("<III", executable, position)
        if missing and (offset, hd, bd) == (0xFFFFFFFF,) * 3:
            return
        bank = by_offset.get(offset)
        if bank is None or bd != bank.bd_size:
            raise ValueError(f"Referência Sony inconsistente no executável: 0x{position:X}")
        if hd != bank.hd_size:
            # Both language tables in the original UN4 have a stale HD length
            # for id 75. Id 76 points at that same bank with the actual length.
            following = struct.unpack_from("<III", executable, position + 12)
            allowed = (kind == "main" and resource_id == 75
                       and hd == 8976 and bank.hd_size == 4064
                       and following == (offset, bank.hd_size, bank.bd_size))
            if not allowed:
                raise ValueError(f"Tamanho HD Sony inconsistente no executável: 0x{position:X}")
        result.append(BankReference(position, bank.index, language, resource_id, kind))

    add(common, "Compartilhado", None, "common")
    for language_index in range(languages):
        language = ("Inglês", "Japonês")[language_index]
        for resource_id in range(count):
            add(main + (language_index * count + resource_id) * 12,
                language, resource_id, "main", missing=True)
        for global_id in range(globals_count):
            add(global_at + (language_index * globals_count + global_id) * 12,
                language, None, "global")
    return tuple(result)
