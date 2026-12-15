"""Tes MiniRegex: perilaku asli, dibandingkan dengan modul `re` bawaan."""

import re
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from regex import RegexError, compile


class TestLiteralDanTitik(unittest.TestCase):
    def test_literal_cocok(self):
        m = compile("cirebon").search("kota cirebon jawa barat")
        self.assertIsNotNone(m)
        self.assertEqual(m.group(), "cirebon")
        self.assertEqual(m.span(), (5, 12))

    def test_literal_tidak_cocok(self):
        self.assertIsNone(compile("bandung").search("kota cirebon"))

    def test_titik_satu_karakter_apa_saja(self):
        self.assertEqual(compile("c.rebon").search("cirebon").group(), "cirebon")
        self.assertEqual(compile("c.rebon").search("carebon").group(), "carebon")

    def test_titik_tidak_menyeberang_baris_baru(self):
        self.assertIsNone(compile("a.b").search("a\nb"))


class TestKuantifier(unittest.TestCase):
    def test_bintang_nol_atau_lebih(self):
        self.assertEqual(compile("ab*c").match("ac").group(), "ac")
        self.assertEqual(compile("ab*c").match("abbbc").group(), "abbbc")

    def test_plus_satu_atau_lebih(self):
        self.assertIsNone(compile("ab+c").match("ac"))
        self.assertEqual(compile("ab+c").match("abc").group(), "abc")

    def test_tanya_opsional(self):
        self.assertEqual(compile("colou?r").match("color").group(), "color")
        self.assertEqual(compile("colou?r").match("colour").group(), "colour")

    def test_kuantifier_greedy(self):
        self.assertEqual(compile("a+").match("aaaa").group(), "aaaa")
        self.assertEqual(compile("a.*b").match("axbxb").group(), "axbxb")


class TestAlternasiDanGrup(unittest.TestCase):
    def test_alternasi(self):
        self.assertEqual(compile("kucing|anjing").search("ada anjing").group(), "anjing")
        self.assertEqual(compile("kucing|anjing").search("ada kucing").group(), "kucing")

    def test_grup_untuk_presedensi(self):
        self.assertEqual(compile("(ab)+").match("ababab").group(), "ababab")
        self.assertEqual(compile("a(b|c)d").match("acd").group(), "acd")

    def test_alternasi_di_dalam_grup_dengan_kuantifier(self):
        self.assertEqual(compile("(ha)+").match("hahaha").group(), "hahaha")


class TestKelasKarakter(unittest.TestCase):
    def test_kelas_daftar(self):
        self.assertEqual(compile("[aeiou]+").search("bcdfaueo").group(), "aueo")

    def test_kelas_rentang(self):
        self.assertEqual(compile("[0-9]+").search("harga 260000").group(), "260000")
        self.assertEqual(compile("[a-z]+").search("123abc456").group(), "abc")

    def test_kelas_negasi(self):
        self.assertEqual(compile("[^0-9]+").search("123abc456").group(), "abc")

    def test_strip_di_ujung_kelas_literal(self):
        self.assertEqual(compile("[a-]+").match("a-a-").group(), "a-a-")


class TestEscape(unittest.TestCase):
    def test_digit_word_space(self):
        self.assertEqual(compile(r"\d+").search("umur 25 tahun").group(), "25")
        self.assertEqual(compile(r"\w+").search("  halo_123 ").group(), "halo_123")
        self.assertEqual(compile(r"a\sb").search("a b").group(), "a b")

    def test_negasi_escape(self):
        self.assertEqual(compile(r"\D+").search("123abc").group(), "abc")
        self.assertEqual(compile(r"\S+").search("  kata ").group(), "kata")

    def test_escape_literal_metachar(self):
        self.assertEqual(compile(r"a\.b").search("a.b").group(), "a.b")
        self.assertIsNone(compile(r"a\.b").search("axb"))
        self.assertEqual(compile(r"harga \$5").search("harga $5").group(), "harga $5")

    def test_escape_di_dalam_kelas(self):
        self.assertEqual(compile(r"[\d.]+").search("v1.2.3").group(), "1.2.3")


class TestAnchor(unittest.TestCase):
    def test_anchor_awal(self):
        self.assertIsNotNone(compile("^halo").search("halo dunia"))
        self.assertIsNone(compile("^halo").search("bilang halo"))

    def test_anchor_akhir(self):
        self.assertIsNotNone(compile("dunia$").search("halo dunia"))
        self.assertIsNone(compile("dunia$").search("dunia halo"))

    def test_anchor_keduanya(self):
        self.assertIsNotNone(compile("^abc$").search("abc"))
        self.assertIsNone(compile("^abc$").search("xabc"))
        self.assertIsNone(compile("^abc$").search("abcx"))


class TestMatchSearchFindall(unittest.TestCase):
    def test_match_hanya_di_awal(self):
        self.assertIsNone(compile("cirebon").match("kota cirebon"))
        self.assertEqual(compile("kota").match("kota cirebon").group(), "kota")

    def test_fullmatch_seluruh_teks(self):
        self.assertIsNotNone(compile(r"\d+").fullmatch("12345"))
        self.assertIsNone(compile(r"\d+").fullmatch("123a"))

    def test_findall_semua_kemunculan(self):
        self.assertEqual(compile(r"\d+").findall("a12 b345 c6"), ["12", "345", "6"])
        self.assertEqual(compile(r"[a-z]+").findall("12ab34cd"), ["ab", "cd"])

    def test_findall_tidak_ada(self):
        self.assertEqual(compile(r"\d+").findall("tidak ada angka"), [])


class TestBandingkanRe(unittest.TestCase):
    """Pola-pola ini harus sepakat dengan modul re bawaan.

    Catatan: MiniRegex leftmost-longest (ala POSIX), re leftmost-first,
    jadi kasus alternasi yang hasilnya beda sengaja tidak dimasukkan.
    """

    def test_sepakat_dengan_re(self):
        kasus = [
            (r"halo", "bilang halo dunia"),
            (r"[0-9]+", "tiket 260000 rupiah"),
            (r"[a-z]+@[a-z]+\.[a-z]+", "email adyshinyo@gmail.com ya"),
            (r"ab*c", "xxabbbcyy"),
            (r"(foo|bar)baz", "xxbarbazyy"),
            (r"^\w+", "halo dunia"),
            (r"\w+$", "halo dunia"),
            (r"[^aeiou\s]+", "bcdfg aeiou"),
            (r"colou?r", "the colour red"),
            (r"a+b+", "xaabbb y"),
            (r"\s+", "satu  dua"),
            (r".*mendung.*", "mega mendung cirebon"),
        ]
        for pola, teks in kasus:
            with self.subTest(pola=pola, teks=teks):
                milik_kita = compile(pola).search(teks)
                milik_re = re.search(pola, teks)
                self.assertEqual(
                    None if milik_kita is None else milik_kita.span(),
                    None if milik_re is None else milik_re.span(),
                )

    def test_findall_sepakat_dengan_re(self):
        for pola, teks in [(r"\d+", "a1 b22 c333"), (r"[A-Z][a-z]+", "Halo Dunia Cirebon")]:
            with self.subTest(pola=pola):
                self.assertEqual(compile(pola).findall(teks), re.findall(pola, teks))


class TestTanpaBacktrackingKatastrofik(unittest.TestCase):
    def test_pola_jahat_selesai_cepat(self):
        # (a+)+$ di mesin backtracking meledak eksponensial;
        # simulasi NFA harus selesai linear.
        pola = compile(r"(a+)+$")
        teks = "a" * 40 + "b"
        mulai = time.perf_counter()
        hasil = pola.match(teks)
        durasi = time.perf_counter() - mulai
        self.assertIsNone(hasil)
        self.assertLess(durasi, 1.0)

    def test_pola_jahat_lainnya(self):
        pola = compile(r"(a|aa)+$")
        self.assertIsNone(pola.match("a" * 40 + "b"))


class TestError(unittest.TestCase):
    def test_kurung_tidak_ditutup(self):
        with self.assertRaises(RegexError):
            compile("(abc")

    def test_kurung_tutup_berlebih(self):
        with self.assertRaises(RegexError):
            compile("abc)")

    def test_kuantifier_tanpa_target(self):
        with self.assertRaises(RegexError):
            compile("*abc")

    def test_kelas_tidak_ditutup(self):
        with self.assertRaises(RegexError):
            compile("[abc")

    def test_backslash_di_akhir(self):
        with self.assertRaises(RegexError):
            compile("abc\\")

    def test_rentang_terbalik(self):
        with self.assertRaises(RegexError):
            compile("[z-a]")


if __name__ == "__main__":
    unittest.main()
