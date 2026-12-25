"""Lista zwrotów (zwroty.tsv): czytanie, rozwijanie zapisu i szukanie w tekście.

Zapis w liście: (a|b) wybór, [x] opcjonalne, \\ przed zwykłym nawiasem,
\\u202f znak o podanym numerze, „ … ” luka na dowolne słowa w tym samym zdaniu.
"""

import csv
import re
from bisect import bisect_left, bisect_right
from dataclasses import dataclass
from pathlib import Path

LISTA = Path(__file__).with_name("zwroty.tsv")
LITERY = "aąbcćdeęfghijklłmnńoópqrsśtuvwxyzźż"
LITERY += LITERY.upper() + "0123456789"
KONIEC_ZDANIA = ".!?"
WSTEP = " ,.–"  # od tych znaków zwrot się zaczyna, ale kolor rusza dopiero od słowa


@dataclass(frozen=True)
class Wpis:
    poziom: int  # 3 prawie pewne, 2 mocny sygnał, 1 słaby sygnał, 0 wyjątek: nie zaznaczaj
    grupa: str
    zwrot: str  # zapis z pliku
    ai: int  # ile razy na milion słów piszą to modele
    ludzie: int  # a ile razy ludzie
    czesci: tuple  # dosłowne ciągi; w schemacie z luką dwie takie krotki


def rozwin(wzor):
    """'(ma|mają) [bardzo ]duże' → ('ma bardzo duże', 'ma duże', 'mają bardzo duże', …)"""

    def ciag(i, koniec):
        wyniki = {""}
        while i < len(wzor) and wzor[i] not in koniec:
            z = wzor[i]
            if wzor.startswith("\\u", i):
                kawalki, i = {chr(int(wzor[i + 2 : i + 6], 16))}, i + 6
            elif z == "\\":
                kawalki, i = {wzor[i + 1]}, i + 2
            elif z in "([":
                zamyka = ")" if z == "(" else "]"
                kawalki, i = set(), i + 1
                while True:
                    czesc, i = ciag(i, "|" + zamyka)
                    kawalki |= czesc
                    if i >= len(wzor):
                        raise ValueError(f"Brak „{zamyka}” we wzorze: {wzor}")
                    i += 1
                    if wzor[i - 1] == zamyka:
                        break
                if z == "[":
                    kawalki.add("")
            else:
                kawalki, i = {z}, i + 1
            wyniki = {a + b for a in wyniki for b in kawalki}
        return wyniki, i

    return tuple(sorted({re.sub(" +", " ", c).rstrip(" ").lower() for c in ciag(0, "")[0]}))


def wczytaj(plik=LISTA):
    wpisy = []
    with open(plik, encoding="utf-8", newline="") as f:
        for w in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            czesci = tuple(rozwin(c) for c in w["zwrot"].split(" … "))
            if len(czesci) > 2 or w["poziom"] not in "0123":
                raise ValueError(f"Zły wpis: {w}")
            wpisy.append(Wpis(int(w["poziom"]), w["grupa"], w["zwrot"], int(w["AI"] or 0), int(w["ludzie"] or 0), czesci))
    return wpisy


def regex(ciagi):
    """Jedno wyrażenie na wszystkie ciągi: najdłuższy wygrywa, a „rola” nie pasuje do „kontrola”."""
    drzewo = {}
    for ciag in ciagi:
        galaz = drzewo
        for znak in ciag:
            galaz = galaz.setdefault(znak, {})
        galaz["koniec"] = True

    def zapis(galaz):
        dalej = []
        for znak in sorted(galaz.keys() - {"koniec"}):
            wzor = "[ \u00a0]" if znak == " " else re.sub(r"[\\^$.|?*+()\[\]{}]", r"\\\g<0>", znak)
            dalej.append(wzor + zapis(galaz[znak]))
        if not dalej:
            return ""
        calosc = dalej[0] if len(dalej) == 1 and "koniec" not in galaz else f"(?:{'|'.join(dalej)})"
        return calosc + "?" * ("koniec" in galaz)

    litera = "[0-9a-ząćęłńóśźż]"
    return f"(?<!{litera}(?={litera}))(?:{zapis(drzewo)})(?!(?<={litera}){litera})"


def poczatek(ciag):
    """Od którego znaku kolorować: „, ukazując” zaczyna się od „u”."""
    return next((i for i, z in enumerate(ciag) if z not in WSTEP), 0)


class Szukacz:
    """Znajduje w tekście dokładnie to, co zaznacza czcionka (pilnują tego testy)."""

    def __init__(self, wpisy):
        self.zwroty, schematy = {}, {}
        for w in wpisy:
            if len(w.czesci) == 1:
                for c in w.czesci[0]:
                    if c not in self.zwroty or self.zwroty[c].poziom < w.poziom:
                        self.zwroty[c] = w
            else:
                for c in w.czesci[0]:
                    schematy.setdefault((w.poziom, w.czesci[1]), {})[c] = w
        self.wzor = re.compile(regex(self.zwroty), re.I)
        self.schematy = [
            (pierwsze, re.compile(regex(pierwsze), re.I), re.compile(regex(druga), re.I))
            for (_, druga), pierwsze in sorted(schematy.items(), key=kolejnosc_schematow)
        ]

    def szukaj(self, tekst):
        """[(początek, koniec, wpis), …] po kolei; najpierw schematy, potem zwroty."""
        wynik = []
        for pierwsze, wzor1, wzor2 in self.schematy:
            for m, wpis in list(self._pary(tekst, pierwsze, wzor1, wzor2)):
                wynik.append((m.start() + poczatek(m[0]), m.end(), wpis))
                tekst = tekst[: m.start()] + "\n" * len(m[0]) + tekst[m.end() :]
        for m in self.wzor.finditer(tekst):
            if (wpis := self.zwroty[klucz(m[0])]).poziom:
                wynik.append((m.start() + poczatek(m[0]), m.end(), wpis))
        return sorted(wynik, key=lambda w: w[:2])

    def _pary(self, tekst, pierwsze, wzor1, wzor2):
        """Obie części muszą stać w jednym zdaniu i w jednym wierszu."""
        poczatki = list(wzor1.finditer(tekst))
        konce, i, drugie = [m.end() for m in poczatki], 0, []

        def razem(a, b):
            return not re.search(r"[.!?\n]", tekst[a:b])

        while poczatki and (m := wzor2.search(tekst, max(i, konce[0]))):
            k = bisect_right(konce, m.start())
            if razem(konce[k - 1], m.start()) and (k == len(konce) or konce[k] > m.end()):
                drugie.append(m)
                i = m.end()
            else:
                i = m.start() + 1
        starty = [m.start() for m in drugie]
        for m in poczatki:
            k = bisect_left(starty, m.end())
            if k < len(starty) and razem(m.end(), starty[k]) and (k == 0 or starty[k - 1] < m.start()):
                yield m, pierwsze[klucz(m[0])]
        for m in drugie:
            k = bisect_right(konce, m.start())
            yield m, pierwsze[klucz(poczatki[k - 1][0])]


def kolejnosc_schematow(schemat):
    """Najpierw pewniejsze: „to nie tylko … , ale” przed „to nie … , ale”."""
    (poziom, druga), _ = schemat
    return -poziom, druga


def klucz(tekst):
    return tekst.lower().replace("\u00a0", " ")
