# Build Your Own Regex Engine

Mesin regex dari nol, Python murni tanpa modul `re`: parser
recursive-descent, konstruksi Thompson menjadi NFA, lalu simulasi NFA
yang melacak semua state sekaligus. Karena tidak ada backtracking,
pola jahat seperti `(a+)+$` selesai dalam hitungan milidetik, bukan
menggantung eksponensial.

## Cara pakai

```python
from regex import compile

compile(r"\d+").findall("tiket 260000, berangkat 26 Desember")
# ['260000', '26']

m = compile(r"[\w.]+@[\w.]+\.[a-z]+").search("email adyshinyo@gmail.com ya")
m.group(), m.span()  # ('adyshinyo@gmail.com', (6, 24))

compile(r"^halo").search("halo dunia")   # Match
compile(r"\d+").fullmatch("123a")        # None
```

Demo lengkap: `python3 examples/demo_regex.py`
Tes: `python3 -m unittest discover tests` (36 tes, termasuk
perbandingan span dengan modul `re` bawaan)

## Sintaks yang didukung

| Pola | Arti |
|---|---|
| `abc` | literal |
| `.` | karakter apa saja kecuali baris baru |
| `a*` `a+` `a?` | nol/lebih, satu/lebih, opsional (greedy) |
| `a\|b` | alternasi |
| `(ab)+` | grup untuk pengelompokan/presedensi |
| `[a-z]` `[^0-9]` | kelas karakter, rentang, negasi |
| `^` `$` | anchor awal/akhir teks |
| `\d \w \s` | digit, kata, spasi (negasi: `\D \W \S`) |
| `\.` `\$` | escape literal metakarakter |

Pola tidak valid (kurung tak ditutup, kuantifier tanpa target, kelas
tak ditutup, rentang terbalik, backslash menggantung) melempar
`RegexError`.

## Cara kerja

1. **Parser** mengubah pola menjadi pohon sintaks dengan presedensi
   yang benar: alternasi paling longgar, lalu konkatenasi, lalu
   kuantifier menempel ke atom sebelumnya.
2. **Konstruksi Thompson** mengubah tiap node AST menjadi fragmen NFA
   kecil (state awal + state akhir) dan menyambungnya dengan transisi
   epsilon: konkatenasi menyambung ujung ke awal, alternasi bercabang
   dari satu state, `*`/`+`/`?` menambah jalan pintas dan putaran.
3. **Simulasi** memelihara himpunan semua state yang mungkin aktif.
   Tiap karakter, himpunan itu maju serentak lewat transisi yang
   cocok, lalu ditutup dengan epsilon-closure (anchor `^`/`$` dicek
   terhadap posisi saat itu). Tidak ada tebakan yang diurungkan,
   jadi kompleksitasnya O(panjang teks × jumlah state).

## Kenapa bukan backtracking?

Mesin backtracking (termasuk `re` bawaan Python) mencoba satu jalan,
dan kalau gagal mundur mencoba jalan lain. Pada pola bersarang
seperti `(a+)+$` melawan 40 huruf `a` diikuti `b`, jumlah jalan yang
dicoba meledak eksponensial — ini sumber serangan ReDoS yang nyata.
Simulasi NFA tidak pernah memilih jalan: semua kemungkinan hidup
bersamaan dalam satu himpunan, jadi kasus terburuknya tetap linear
terhadap panjang teks. Di demo, pola itu selesai dalam 0,1 ms.

## Batasan jujur

- **Leftmost-longest** (ala POSIX), bukan leftmost-first ala `re`:
  `a|ab` terhadap `"ab"` menghasilkan `"ab"` di sini, `"a"` di `re`.
- Grup hanya untuk presedensi: tidak ada grup tangkap bernomor,
  backreference, lookaround, kuantifier `{m,n}`, atau flag.
- `search` mencoba tiap posisi awal secara terpisah, jadi kasus
  terburuknya O(n² × state) untuk teks panjang — tetap polinomial,
  tapi bukan secepat mesin produksi.

## Lisensi

MIT
