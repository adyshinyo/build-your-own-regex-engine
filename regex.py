"""MiniRegex — mesin regex dari nol, Python murni.

Tiga tahap klasik:

1. **Parser** recursive-descent: pola teks -> pohon sintaks (AST).
2. **Konstruksi Thompson**: AST -> NFA (nondeterministic finite automaton)
   dari fragmen-fragmen kecil yang disambung transisi epsilon.
3. **Simulasi NFA**: semua state yang mungkin dilacak sekaligus sebagai
   himpunan, satu karakter sekali jalan. Tidak ada backtracking, jadi
   tidak ada ledakan eksponensial pada pola jahat seperti ``(a+)+$``
   (yang membuat mesin backtracking menggantung). Kompleksitasnya
   O(panjang teks x jumlah state).

Semantiknya *leftmost-longest* (ala POSIX): kecocokan paling kiri menang,
dan di posisi itu yang terpanjang. Modul ``re`` bawaan Python
*leftmost-first* (urutan alternasi menentukan), jadi hasil bisa beda pada
pola seperti ``a|ab`` terhadap ``"ab"`` — di sini ``"ab"``, di ``re``
``"a"``.

Didukung: literal, ``.``, ``*``, ``+``, ``?``, ``|``, ``()`` untuk
pengelompokan, kelas ``[...]`` (rentang, negasi ``[^...]``), anchor
``^`` dan ``$``, escape ``\\d \\w \\s`` beserta negasinya ``\\D \\W \\S``,
dan escape literal metakarakter (``\\.`` ``\\$`` dst).

Tidak didukung (sengaja, demi kesederhanaan): grup tangkap bernomor,
backreference, lookaround, kuantifier ``{m,n}``, dan flag. Grup di sini
hanya untuk presedensi.
"""


class RegexError(Exception):
    """Pola regex tidak valid."""


# ---------------------------------------------------------------- AST


class _Literal:
    __slots__ = ("char",)

    def __init__(self, char):
        self.char = char


class _Dot:
    __slots__ = ()


class _Class:
    """Kelas karakter: himpunan karakter + rentang, mungkin dinegasikan."""

    __slots__ = ("chars", "ranges", "negated", "predicates")

    def __init__(self, chars, ranges, negated, predicates=()):
        self.chars = chars
        self.ranges = ranges
        self.negated = negated
        self.predicates = predicates  # untuk \d \w \s di dalam kelas

    def matches(self, char):
        inside = (
            char in self.chars
            or any(lo <= char <= hi for lo, hi in self.ranges)
            or any(pred(char) for pred in self.predicates)
        )
        return not inside if self.negated else inside


class _Anchor:
    __slots__ = ("kind",)  # "start" untuk ^, "end" untuk $

    def __init__(self, kind):
        self.kind = kind


class _Concat:
    __slots__ = ("parts",)

    def __init__(self, parts):
        self.parts = parts


class _Alternate:
    __slots__ = ("options",)

    def __init__(self, options):
        self.options = options


class _Repeat:
    __slots__ = ("node", "minimum", "maximum")  # maximum None = tak terbatas

    def __init__(self, node, minimum, maximum):
        self.node = node
        self.minimum = minimum
        self.maximum = maximum


class _Empty:
    __slots__ = ()


_PREDICATES = {
    "d": str.isdigit,
    "w": lambda c: c == "_" or c.isalnum(),
    "s": str.isspace,
}
_PREDICATES.update(
    {k.upper(): (lambda pred: lambda c: not pred(c))(v) for k, v in list(_PREDICATES.items())}
)

_SIMPLE_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "f": "\f", "v": "\v", "0": "\0"}


# ---------------------------------------------------------------- parser


class _Parser:
    def __init__(self, pattern):
        self.pattern = pattern
        self.pos = 0

    def peek(self):
        return self.pattern[self.pos] if self.pos < len(self.pattern) else None

    def advance(self):
        char = self.peek()
        self.pos += 1
        return char

    def parse(self):
        node = self.parse_alternation()
        if self.pos != len(self.pattern):
            raise RegexError(f"karakter tak terduga {self.peek()!r} di posisi {self.pos}")
        return node

    def parse_alternation(self):
        options = [self.parse_concat()]
        while self.peek() == "|":
            self.advance()
            options.append(self.parse_concat())
        return options[0] if len(options) == 1 else _Alternate(options)

    def parse_concat(self):
        parts = []
        while self.peek() is not None and self.peek() not in "|)":
            parts.append(self.parse_repeat())
        if not parts:
            return _Empty()
        return parts[0] if len(parts) == 1 else _Concat(parts)

    def parse_repeat(self):
        node = self.parse_atom()
        while self.peek() in ("*", "+", "?"):
            quantifier = self.advance()
            minimum, maximum = {"*": (0, None), "+": (1, None), "?": (0, 1)}[quantifier]
            node = _Repeat(node, minimum, maximum)
        return node

    def parse_atom(self):
        char = self.peek()
        if char in ("*", "+", "?"):
            raise RegexError(f"kuantifier {char!r} tanpa target di posisi {self.pos}")
        self.advance()
        if char == "(":
            node = self.parse_alternation()
            if self.peek() != ")":
                raise RegexError("kurung buka tidak ditutup")
            self.advance()
            return node
        if char == "[":
            return self.parse_class()
        if char == ".":
            return _Dot()
        if char == "^":
            return _Anchor("start")
        if char == "$":
            return _Anchor("end")
        if char == "\\":
            return self.parse_escape(in_class=False)
        return _Literal(char)

    def parse_escape(self, in_class):
        char = self.advance()
        if char is None:
            raise RegexError("backslash di akhir pola")
        if char in _PREDICATES:
            if in_class:
                return ("predicate", _PREDICATES[char])
            return _Class(frozenset(), (), False, (_PREDICATES[char],))
        literal = _SIMPLE_ESCAPES.get(char, char)
        if in_class:
            return ("char", literal)
        return _Literal(literal)

    def parse_class(self):
        negated = False
        if self.peek() == "^":
            negated = True
            self.advance()
        chars = set()
        ranges = []
        predicates = []
        first = True
        while True:
            char = self.peek()
            if char is None:
                raise RegexError("kelas karakter tidak ditutup")
            if char == "]" and not first:
                self.advance()
                break
            first = False
            item = self.parse_class_item()
            # Rentang lo-hi, kecuali '-' di ujung (literal).
            if (
                item[0] == "char"
                and self.peek() == "-"
                and self.pos + 1 < len(self.pattern)
                and self.pattern[self.pos + 1] != "]"
            ):
                self.advance()  # buang '-'
                hi = self.parse_class_item()
                if hi[0] != "char":
                    raise RegexError("ujung rentang kelas harus karakter")
                if item[1] > hi[1]:
                    raise RegexError(f"rentang terbalik {item[1]}-{hi[1]}")
                ranges.append((item[1], hi[1]))
            elif item[0] == "char":
                chars.add(item[1])
            else:
                predicates.append(item[1])
        return _Class(frozenset(chars), tuple(ranges), negated, tuple(predicates))

    def parse_class_item(self):
        if self.peek() == "\\":
            self.advance()
            return self.parse_escape(in_class=True)
        return ("char", self.advance())


# ---------------------------------------------------------------- NFA


class _State:
    __slots__ = ("epsilon", "transitions", "assertions", "accepting")

    def __init__(self):
        self.epsilon = []  # state tujuan tanpa mengonsumsi karakter
        self.transitions = []  # (predikat karakter, state tujuan)
        self.assertions = []  # (jenis anchor, state tujuan)
        self.accepting = False


class _Fragment:
    __slots__ = ("start", "end")

    def __init__(self, start, end):
        self.start = start
        self.end = end


def _build(node):
    """Konstruksi Thompson: AST -> fragmen NFA (start, end)."""
    if isinstance(node, _Empty):
        start, end = _State(), _State()
        start.epsilon.append(end)
        return _Fragment(start, end)
    if isinstance(node, _Literal):
        start, end = _State(), _State()
        char = node.char
        start.transitions.append((lambda c, char=char: c == char, end))
        return _Fragment(start, end)
    if isinstance(node, _Dot):
        start, end = _State(), _State()
        start.transitions.append((lambda c: c != "\n", end))
        return _Fragment(start, end)
    if isinstance(node, _Class):
        start, end = _State(), _State()
        start.transitions.append((node.matches, end))
        return _Fragment(start, end)
    if isinstance(node, _Anchor):
        start, end = _State(), _State()
        start.assertions.append((node.kind, end))
        return _Fragment(start, end)
    if isinstance(node, _Concat):
        fragment = _build(node.parts[0])
        for part in node.parts[1:]:
            nxt = _build(part)
            fragment.end.epsilon.append(nxt.start)
            fragment = _Fragment(fragment.start, nxt.end)
        return fragment
    if isinstance(node, _Alternate):
        start, end = _State(), _State()
        for option in node.options:
            fragment = _build(option)
            start.epsilon.append(fragment.start)
            fragment.end.epsilon.append(end)
        return _Fragment(start, end)
    if isinstance(node, _Repeat):
        inner = _build(node.node)
        start, end = _State(), _State()
        start.epsilon.append(inner.start)
        inner.end.epsilon.append(end)
        if node.minimum == 0:
            start.epsilon.append(end)  # boleh dilewati
        if node.maximum is None:
            inner.end.epsilon.append(inner.start)  # boleh berputar lagi
        return _Fragment(start, end)
    raise AssertionError(f"node AST tak dikenal: {node!r}")


# ---------------------------------------------------------------- hasil


class Match:
    __slots__ = ("_text", "_start", "_end")

    def __init__(self, text, start, end):
        self._text = text
        self._start = start
        self._end = end

    def group(self):
        return self._text[self._start : self._end]

    def span(self):
        return (self._start, self._end)

    def start(self):
        return self._start

    def end(self):
        return self._end

    def __repr__(self):
        return f"<Match {self.span()} {self.group()!r}>"


# ---------------------------------------------------------------- mesin


class Regex:
    def __init__(self, pattern):
        self.pattern = pattern
        fragment = _build(_Parser(pattern).parse())
        fragment.end.accepting = True
        self._start = fragment.start

    def _closure(self, states, text, pos):
        """Semua state yang terjangkau lewat epsilon/assertion di posisi ini."""
        result = set()
        stack = list(states)
        while stack:
            state = stack.pop()
            if state in result:
                continue
            result.add(state)
            stack.extend(state.epsilon)
            for kind, target in state.assertions:
                if kind == "start" and pos == 0:
                    stack.append(target)
                elif kind == "end" and (
                    pos == len(text) or (pos == len(text) - 1 and text[pos] == "\n")
                ):
                    stack.append(target)
        return result

    def _longest_from(self, text, start):
        """Akhir terpanjang kecocokan yang mulai tepat di `start`, atau None."""
        current = self._closure({self._start}, text, start)
        best = start if any(s.accepting for s in current) else None
        pos = start
        while pos < len(text) and current:
            char = text[pos]
            nxt = {
                target
                for state in current
                for predicate, target in state.transitions
                if predicate(char)
            }
            if not nxt:
                break
            pos += 1
            current = self._closure(nxt, text, pos)
            if any(s.accepting for s in current):
                best = pos
        return best

    def match(self, text):
        """Kecocokan yang mulai di awal teks (seperti re.match)."""
        end = self._longest_from(text, 0)
        return None if end is None else Match(text, 0, end)

    def fullmatch(self, text):
        """Seluruh teks harus cocok."""
        end = self._longest_from(text, 0)
        return Match(text, 0, end) if end == len(text) else None

    def search(self, text):
        """Kecocokan paling kiri; di posisi itu, yang terpanjang."""
        for start in range(len(text) + 1):
            end = self._longest_from(text, start)
            if end is not None:
                return Match(text, start, end)
        return None

    def findall(self, text):
        """Semua kecocokan tak tumpang tindih, sebagai daftar string."""
        results = []
        pos = 0
        while pos <= len(text):
            found = None
            for start in range(pos, len(text) + 1):
                end = self._longest_from(text, start)
                if end is not None:
                    found = (start, end)
                    break
            if found is None:
                break
            start, end = found
            results.append(text[start:end])
            pos = end + 1 if end == start else end  # kecocokan kosong: maju satu
        return results

    def __repr__(self):
        return f"Regex({self.pattern!r})"


def compile(pattern):
    """Kompilasi pola menjadi objek Regex."""
    return Regex(pattern)
