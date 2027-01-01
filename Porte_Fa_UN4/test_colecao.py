"""Testes da coleção local sem precisar de ISO, GPU ou cartão do jogador."""
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from jogar import parser, validate_options
from mods import DISC, ELF, SECTOR, digest, mount, save_json, select


class Colecao(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.key = "PRG/TEXTENG.BIN"
        iso = self.root / "teste.iso"
        iso.write_bytes(bytes(24 * SECTOR))
        entry = SimpleNamespace(extent=22, size=30, record_offset=18 * SECTOR + 44)
        self.image = SimpleNamespace(path=iso, size=iso.stat().st_size, entries={self.key: entry})

    def mod(self, name, content, key=None):
        folder = self.root / name
        key = key or self.key
        file = folder / "rev" / key
        file.parent.mkdir(parents=True)
        file.write_bytes(content)
        save_json(folder / "mod.json", {"version": 1, "base": DISC["un4"], "revision": "rev",
                  "files": {key: {"sha256": digest(file), "bytes": len(content)}}})
        return folder

    def test_prioridade_e_grupo(self):
        mods = [self.mod("um", b"1"), self.mod("dois", b"2")]
        files, conflicts = select(self.image, mods, {"texts"})
        self.assertEqual(files[self.key].read_bytes(), b"2")
        self.assertEqual(len(conflicts), 1)
        self.assertEqual(select(self.image, mods, {"voices"}), ({}, []))

    def test_recusa_mod_corrompido(self):
        mod = self.mod("um", b"1")
        (mod / "rev" / self.key).write_bytes(b"2")
        with self.assertRaisesRegex(ValueError, "Integridade"):
            select(self.image, [mod], {"texts"})

    def test_plvoice_ausente_e_truncado(self):
        key = "DATA/PLVOICE.AFS"
        self.image.entries[key] = self.image.entries[self.key]
        mod = self.mod("Demo_V8", b"abc", key)
        payload = mod / "rev" / key
        payload.write_bytes(b"a")
        with self.assertRaisesRegex(ValueError, "1 bytes.*3 bytes"):
            select(self.image, [mod], {"voices"})
        payload.unlink()
        with self.assertRaisesRegex(ValueError, "Arquivo ausente") as ctx:
            select(self.image, [mod], {"voices"})
        self.assertIn(str(payload), str(ctx.exception))
        self.assertEqual(select(self.image, [mod], {"texts"}), ({}, []))

    def test_tabela_sony_incompleta(self):
        with self.assertRaisesRegex(ValueError, "Sony"):
            select(self.image, [self.mod("um", b"1", ELF)], {"voices"})

    def test_expansao_virtual(self):
        before = digest(self.image.path)
        mod = self.mod("um", bytes(SECTOR + 7))
        files, _ = select(self.image, [mod], {"texts"})
        folder = self.root / "mapa"
        mount(self.image, files, folder)
        def both(n):
            return struct.pack("<I", n) + struct.pack(">I", n)
        self.assertEqual((folder / "16.sector").read_bytes()[80:88], both(26))
        self.assertEqual((folder / "18.sector").read_bytes()[46:62], both(24) + both(SECTOR + 7))
        self.assertEqual(digest(self.image.path), before)

    def test_capturas_opcionais(self):
        self.assertEqual(parser().parse_args(["un4", "--teste", "a"]).cada, 0)
        self.assertEqual(parser().parse_args(["un4", "--cada", "300"]).cada, 300)
        with self.assertRaisesRegex(ValueError, "capturas"):
            validate_options(parser().parse_args(["un4", "--cada", "-1"]), self.root)

    def test_experimento_isolado(self):
        state = str(self.root / "testes/combate/fim.state")
        base = ["--medir", "60", "--experimento", "--estado", state]
        args = ["un4", "--teste", "diagnostico", *base]
        validate_options(parser().parse_args(args), self.root)
        for invalid in (["un4", *base], ["un5", *args[1:]], [*args, "--mod", "demo"],
                        [*args, "--estado", "outro.state"], [*args, "--fluidez", "120"]):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                validate_options(parser().parse_args(invalid), self.root)


if __name__ == "__main__":
    unittest.main()
