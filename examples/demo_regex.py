"""Demo MiniRegex: cari email, angka, dan pola jahat tanpa backtracking."""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from regex import compile

teks = "Hubungi adyshinyo@gmail.com, tiket Slank Rp260000, berangkat 26 Desember"

print("teks   :", teks)
print("email  :", compile(r"[\w.]+@[\w.]+\.[a-z]+").search(teks).group())
print("angka  :", compile(r"\d+").findall(teks))
print("kata   :", compile(r"[A-Z][a-z]+").findall(teks))
print("anchor :", bool(compile(r"^Hubungi").search(teks)))

# Pola yang membuat mesin backtracking menggantung eksponensial.
jahat = compile(r"(a+)+$")
mulai = time.perf_counter()
hasil = jahat.match("a" * 40 + "b")
print(f"(a+)+$ lawan 40 a + b: {hasil} dalam {(time.perf_counter() - mulai) * 1000:.1f} ms")
