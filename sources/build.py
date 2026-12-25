"""Buduje czcionkę Wodolej: Space Grotesk, który sam zakreśla typowe zwroty AI.

    python sources/build.py        → fonts/Wodolej-Regular.ttf i .woff2, strona/zwroty.js

Cała robota dzieje się w funkcji OpenType `calt` (alternatywy kontekstowe):

1. FORMY      każda litera dowiaduje się, czy stoi na początku, w środku, czy na
              końcu słowa. Dzięki temu „rola” nie znajdzie się w „kontrola”.
2. SCHEMATY   zwroty z luką („to nie … , ale”). Po pierwszej części litery
              przechodzą w stan „czekam”, a gdy druga część się pojawi, wiadomość
              wraca od prawej do lewej i zaznacza też początek.
3. ZWROTY     dosłowne ciągi z listy, najdłuższe najpierw.
4. WYPEŁNIENIE kolor rozlewa się od pierwszej do ostatniej litery zwrotu.
5. SPRZĄTANIE litery robocze wracają do zwykłych.

Kolor to tabele COLR/CPAL w wersji 0, bo czyta je najwięcej programów.
"""

import json
import sys
from collections import defaultdict
from pathlib import Path

from fontTools.colorLib.builder import buildCOLR, buildCPAL
from fontTools.otlLib import builder as otl
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import otTables as ot
from fontTools.varLib.instancer import instantiateVariableFont

sys.path.insert(0, str(Path(__file__).parent))
from zwroty import KONIEC_ZDANIA, LITERY, Szukacz, kolejnosc_schematow, poczatek, regex, wczytaj  # noqa: E402

WERSJA = "1.000"
KATALOG = Path(__file__).resolve().parent
BAZA = KATALOG / "SpaceGrotesk[wght].ttf"
WYNIK = KATALOG.parent / "fonts"

ZNAKI = " \u00a0\u202f,.:;!?-–—()[]{}/\"'„”“*#_%+=&`<>|@†"
POZIOMY = (1, 2, 3)

# Zakreślacz: kolor i przezroczystość, dobrane tak, żeby litery były czytelne
# na jasnym i ciemnym tle. Poziom 3 ma też kreskę, więc czerwień da się odróżnić
# od żółci bez rozpoznawania kolorów.
KOLORY = [
    (0x3D, 0x9B, 0xFF, 0.34),  # 1 słaby sygnał: niebieski
    (0xFF, 0xB0, 0x00, 0.42),  # 2 mocny sygnał: żółty
    (0xFF, 0x3B, 0x4E, 0.36),  # 3 prawie pewne: czerwony
    (0xFF, 0x3B, 0x4E, 1.00),  # kreska poziomu 3
]
DOL, GORA, PROMIEN, ZAPAS = -190, 790, 90, 30
KRESKA = (-190, -136)
PODKRESLENIE = (-130, -96)  # w programach bez kolorowych czcionek


class Czcionka:
    def __init__(self):
        self.font = instantiateVariableFont(TTFont(BAZA, recalcTimestamp=False), {"wght": 400})
        self.cmap = self.font.getBestCmap()
        self.kolejnosc = list(self.font.getGlyphOrder())
        self.warstwy = {}
        self.lookupy = []
        self.kolejka = []  # numery lookupów, które uruchamia calt

    # --- glify -------------------------------------------------------------

    def glif(self, nazwa, szerokosc, rysuj=None):
        pen = TTGlyphPen(self.font["glyf"].glyphs)
        if rysuj:
            rysuj(pen)
        g = pen.glyph()
        g.recalcBounds(self.font["glyf"])
        self.font["glyf"].glyphs[nazwa] = g
        self.font["hmtx"].metrics[nazwa] = (szerokosc, getattr(g, "xMin", 0))
        self.kolejnosc.append(nazwa)
        return nazwa

    def szerokosc(self, nazwa):
        return self.font["hmtx"].metrics[nazwa][0]

    # --- lookupy -----------------------------------------------------------

    def dodaj(self, podtabele, typ, uruchamiaj=False):
        podtabele = [p for p in podtabele if p]
        for p in podtabele:
            p.LookupType = typ
        lookup = ot.Lookup()
        lookup.LookupFlag = 0
        lookup.LookupType = typ
        if typ == 6:  # reguł jest dużo, więc rozszerzone adresy (typ 7)
            rozszerzone = []
            for p in podtabele:
                e = ot.ExtensionSubst()
                e.Format, e.ExtensionLookupType, e.ExtSubTable = 1, typ, p
                rozszerzone.append(e)
            lookup.LookupType, podtabele = 7, rozszerzone
        lookup.SubTable, lookup.SubTableCount = podtabele, len(podtabele)
        self.lookupy.append(lookup)
        nr = len(self.lookupy) - 1
        if uruchamiaj:
            self.kolejka.append(nr)
        return nr

    def zamiana(self, mapa, uruchamiaj=False):
        return self.dodaj([otl.buildSingleSubstSubtable(mapa)], 1, uruchamiaj)

    def kontekst(self, przed, wejscie, po, nr):
        """Jedna reguła na zbiorach glifów: [przed] wejście' [po]."""

        def pokrycie(zbior):
            return otl.buildCoverage(zbior, self.numery)

        st = ot.ChainContextSubst()
        st.Format = 3
        st.BacktrackCoverage = [pokrycie(z) for z in przed]
        st.InputCoverage = [pokrycie(z) for z in wejscie]
        st.LookAheadCoverage = [pokrycie(z) for z in po]
        st.BacktrackGlyphCount = len(przed)
        st.InputGlyphCount = len(wejscie)
        st.LookAheadGlyphCount = len(po)
        rekord = ot.SubstLookupRecord()
        rekord.SequenceIndex, rekord.LookupListIndex = 0, nr
        st.SubstLookupRecord, st.SubstCount = [rekord], 1
        return st

    def wstecz(self, mapa, po):
        st = ot.ReverseChainSingleSubst()
        st.Format = 1
        st.Coverage = otl.buildCoverage(mapa, self.numery)
        st.BacktrackGlyphCount, st.BacktrackCoverage = 0, []
        st.LookAheadGlyphCount = 1
        st.LookAheadCoverage = [otl.buildCoverage(po, self.numery)]
        st.Substitute = [mapa[g] for g in st.Coverage.glyphs]
        st.GlyphCount = len(st.Substitute)
        return st

    def ciagi(self, reguly, klasy, przed=None):
        """Reguły dosłowne: [(klasy kolejnych znaków, [(pozycja, lookup)])].

        Format 2 (klasy glifów). Podtabela mieści 64 kB, więc reguły są
        dzielone, z zachowaniem kolejności od najdłuższej.
        """
        klasy = dict(sorted(klasy.items()))
        numer = {k: i + 1 for i, k in enumerate(klasy)}
        definicja = {g: numer[k] for k, glify in klasy.items() for g in glify}
        reguly = sorted(reguly, key=lambda r: (-len(r[0]), r[0]))
        partie, miejsce = [[]], 0
        for r in reguly:
            waga = 12 + 2 * len(r[0]) + 4 * len(r[1])
            if miejsce + waga > 52000:
                partie.append([])
                miejsce = 0
            partie[-1].append(r)
            miejsce += waga
        podtabele = []
        for partia in partie:
            st = ot.ChainContextSubst()
            st.Format = 2
            grupy = defaultdict(list)
            for ciag, rekordy in partia:
                grupy[numer[ciag[0]]].append((ciag, rekordy))
            pierwsze = [g for k in klasy if numer[k] in grupy for g in klasy[k]]
            st.Coverage = otl.buildCoverage(pierwsze, self.numery)
            st.InputClassDef = self.klasa(ot.InputClassDef, definicja)
            st.LookAheadClassDef = self.klasa(ot.LookAheadClassDef, {})
            st.BacktrackClassDef = self.klasa(
                ot.BacktrackClassDef, {g: 1 for g in przed or ()}
            )
            st.ChainSubClassSet = []
            for k in range(len(klasy) + 1):
                if k not in grupy:
                    st.ChainSubClassSet.append(None)
                    continue
                zbior = ot.ChainSubClassSet()
                zbior.ChainSubClassRule = []
                for ciag, rekordy in grupy[k]:
                    r = ot.ChainSubClassRule()
                    r.Backtrack = [1] if przed else []
                    r.BacktrackGlyphCount = len(r.Backtrack)
                    r.Input = [numer[c] for c in ciag[1:]]
                    r.InputGlyphCount = len(ciag)
                    r.LookAhead, r.LookAheadGlyphCount = [], 0
                    r.SubstLookupRecord = []
                    for pozycja, nr in rekordy:
                        rek = ot.SubstLookupRecord()
                        rek.SequenceIndex, rek.LookupListIndex = pozycja, nr
                        r.SubstLookupRecord.append(rek)
                    r.SubstCount = len(r.SubstLookupRecord)
                    zbior.ChainSubClassRule.append(r)
                zbior.ChainSubClassRuleCount = len(zbior.ChainSubClassRule)
                st.ChainSubClassSet.append(zbior)
            st.ChainSubClassSetCount = len(st.ChainSubClassSet)
            podtabele.append(st)
        return podtabele

    def rozlej(self, start, dowolne, nr):
        """Kolor płynie w prawo: litera po zaznaczonej też staje się zaznaczona."""
        return self.dodaj([self.kontekst([start], [dowolne], [], nr)], 6, True)

    @staticmethod
    def klasa(typ, definicja):
        k = typ()
        k.classDefs = definicja
        return k

    @property
    def numery(self):
        if len(getattr(self, "_numery", ())) != len(self.kolejnosc):
            self._numery = {g: i for i, g in enumerate(self.kolejnosc)}
        return self._numery


def forma(tekst, i):
    """i – początek słowa, m – środek, f – koniec, x – znak albo słowo z jednej litery"""
    if tekst[i] not in LITERY:
        return "x"
    lewa = i > 0 and tekst[i - 1] in LITERY
    prawa = i + 1 < len(tekst) and tekst[i + 1] in LITERY
    return "m" if lewa and prawa else "f" if lewa else "i" if prawa else "x"


def klasa_znaku(znak):
    return " " if znak == "\u00a0" else znak.lower()


def ciag(tekst, pierwszy="n", ostatni="n"):
    """Tekst jako klasy (znak, forma, stan); stan n to każdy zwykły."""
    n = len(tekst) - 1
    return tuple(
        (klasa_znaku(z), forma(tekst, i), pierwszy if i == 0 else ostatni if i == n else "n")
        for i, z in enumerate(tekst)
    )


def prostokat(x0, x1, dol, gora, lewy=0, prawy=0, dolne=True):
    """Kontur prostokąta; lewy i prawy to promienie zaokrągleń."""

    def rysuj(pen):
        naroza = [  # (punkt przed narożnikiem, narożnik, punkt za nim, promień)
            ((x0, gora - lewy), (x0, gora), (x0 + lewy, gora), lewy),
            ((x1 - prawy, gora), (x1, gora), (x1, gora - prawy), prawy),
            ((x1, dol + prawy), (x1, dol), (x1 - prawy, dol), prawy * dolne),
            ((x0 + lewy, dol), (x0, dol), (x0, dol + lewy), lewy * dolne),
        ]
        for nr, (przed, rog, za, promien) in enumerate(naroza):
            idz = pen.lineTo if nr else pen.moveTo
            if promien:
                idz(przed)
                pen.qCurveTo(rog, za)
            else:
                idz(rog)
        pen.closePath()

    return rysuj


def ukryty_znak(szerokosc):
    """␣, żeby zaznaczoną niewidoczną spację było widać."""

    def rysuj(pen):
        x0, x1 = 30, szerokosc - 30
        for x, *y in ((x0, -40, 120), (x1 - 44, -40, 120)):
            prostokat(x, x + 44, *y)(pen)
        prostokat(x0, x1, -40, 4)(pen)

    return rysuj


def buduj(wpisy):
    c = Czcionka()
    baza = {z: c.cmap[ord(z)] for z in LITERY + ZNAKI if ord(z) in c.cmap}
    if baza.get("\u00a0") == baza[" "]:
        del baza["\u00a0"]

    # Glify robocze: nigdy nie trafiają na ekran, więc są puste.
    # Stany: n zwykły · o czekam na drugą część · a koniec pierwszej części ·
    #        b początek drugiej części · c, k to samo co o, a, ale potwierdzone
    szer = c.szerokosc(baza[" "]) * 2 // 3
    baza["\u202f"] = c.cmap[0x202F] = c.glif("uni202F", szer)
    znaczek = c.glif("uni202F.znaczek", szer, ukryty_znak(szer))
    glify = {}
    for z, g in baza.items():
        glify[z, "x", "n"] = g
        for f in "imf" if z in LITERY else "":
            glify[z, f, "n"] = c.glif(f"{g}.{f}", c.szerokosc(g))
    znaki = [(z, f) for z, f, _ in glify]
    for stan in "oabck":
        for z, f in znaki:
            glify[z, f, stan] = c.glif(f"{baza[z]}.{f}{stan}", c.szerokosc(baza[z]))

    def stan(s):
        return [glify[z, f, s] for z, f in znaki]

    def przejscie(z_jakich, do, bez=""):
        return {glify[z, f, s]: glify[z, f, do] for s in z_jakich for z, f in znaki if z not in bez}

    def klasy(**stany):
        """klasy(n="no", k="k"): klasa „n” przyjmuje glify w stanie n lub o."""
        wynik = defaultdict(list)
        for nazwa, przyjmuje in stany.items():
            for z, f in znaki:
                wynik[klasa_znaku(z), f, nazwa] += [glify[z, f, s] for s in przyjmuje]
        return wynik

    # Glify widoczne: litera na kolorze. s początek, m środek, e koniec, o jeden znak.
    # M i E stoją po spacji i malują też ją. Sama spacja zostaje bez koloru, bo przy
    # łamaniu wiersza przeglądarka zostawiłaby po niej kolorowy klocek na końcu linii.
    widoczne, wspolne = {}, {}
    spacja = c.szerokosc(baza[" "])

    def ksztalt(nazwa, szer, *kontur):
        if nazwa not in wspolne:
            wspolne[nazwa] = c.glif(nazwa, szer, prostokat(*kontur))
        return wspolne[nazwa]

    for z, g in baza.items():
        szer, litera = c.szerokosc(g), znaczek if z == "\u202f" else g
        for kraniec in "smeoME":
            lewy, prawy, odstep = kraniec in "so", kraniec in "eoE", spacja * (kraniec in "ME")
            x0, x1 = -ZAPAS * lewy - odstep, szer + ZAPAS * prawy
            rogi = PROMIEN * lewy, PROMIEN * prawy
            podkreslenie = ksztalt(f"podkreslenie{odstep}.{szer}", szer, -odstep, szer, *PODKRESLENIE)

            def z_kreska(pen, czesci=(litera, podkreslenie)):
                for czesc in czesci:
                    pen.addComponent(czesc, (1, 0, 0, 1, 0, 0))

            for p in POZIOMY:
                nazwa = widoczne[z, p, kraniec] = c.glif(f"{g}.{p}{kraniec}", szer, z_kreska)
                pelne = "k" if p == 3 else ""
                warstwy = [(ksztalt(f"tlo{pelne}{kraniec}.{szer}", szer, x0, x1, DOL, GORA, *rogi, p < 3), p - 1)]
                if p == 3:
                    warstwy.append((ksztalt(f"kreska{kraniec}.{szer}", szer, x0, x1, *KRESKA), 3))
                c.warstwy[nazwa] = [*warstwy, (litera, 0xFFFF)]

    # Zamiany pojedynczych liter, wywoływane z reguł poniżej.
    na_forme = {f: c.zamiana({baza[z]: glify[z, f, "n"] for z in baza if z in LITERY}) for f in "imf"}
    na_stan = {
        "a": c.zamiana(przejscie("n", "a")),
        "o": c.zamiana(przejscie("n", "o", bez=KONIEC_ZDANIA)),
        "b": c.zamiana(przejscie("no", "b")),
    }
    na_kolor = {
        (p, kraniec): c.zamiana({g: widoczne[z, p, kraniec] for (z, _, _), g in glify.items()})
        for p in POZIOMY
        for kraniec in "smeo"
    }

    def zaznacz(tekst, p):
        if not p:  # wyjątek: reguła pasuje, ale niczego nie zmienia
            return []
        start, koniec = poczatek(tekst), len(tekst) - 1
        if start == koniec:
            return [(start, na_kolor[p, "o"])]
        return [(start, na_kolor[p, "s"]), (koniec, na_kolor[p, "e"])]

    def rozlej(p):
        zaczete = [widoczne[z, p, kraniec] for z in baza for kraniec in "sm"]
        c.rozlej(zaczete, list(glify.values()), na_kolor[p, "m"])

    # 1. FORMY
    litery = [baza[z] for z in baza if z in LITERY]
    wczesniej = [glify[z, f, "n"] for z in baza if z in LITERY for f in "im"]
    c.dodaj(
        [
            c.kontekst([wczesniej], [litery], [litery], na_forme["m"]),
            c.kontekst([wczesniej], [litery], [], na_forme["f"]),
            c.kontekst([], [litery], [litery], na_forme["i"]),
        ],
        6,
        True,
    )

    obce = {z for w in wpisy for cz in w.czesci for t in cz for z in t} - set(baza)
    if obce:
        raise ValueError(f"Tych znaków z listy nie ma w czcionce: {sorted(obce)}")

    # 2. SCHEMATY
    schematy = defaultdict(list)
    for w in wpisy:
        if len(w.czesci) == 2:
            schematy[w.poziom, w.czesci[1]] += w.czesci[0]
    for (p, druga), pierwsza in sorted(schematy.items(), key=kolejnosc_schematow):
        c.dodaj(c.ciagi([(ciag(t), [(len(t) - 1, na_stan["a"])]) for t in pierwsza], klasy(n="n")), 6, True)
        c.dodaj([c.kontekst([stan("a") + stan("o")], [list(przejscie("n", "o", bez=KONIEC_ZDANIA))], [], na_stan["o"])], 6, True)
        c.dodaj(c.ciagi([(ciag(t), [(0, na_stan["b"])]) for t in druga], klasy(n="no"), przed=stan("a") + stan("o")), 6, True)
        c.dodaj([c.wstecz(przejscie("o", "c") | przejscie("a", "k"), stan("b") + stan("c") + stan("k"))], 8, True)
        c.dodaj(c.ciagi([(ciag(t, ostatni="k"), zaznacz(t, p)) for t in pierwsza], klasy(n="noc", k="k")), 6, True)
        c.dodaj(c.ciagi([(ciag(t, pierwszy="b"), zaznacz(t, p)) for t in druga], klasy(n="noc", b="b")), 6, True)
        rozlej(p)
        c.zamiana(przejscie("oabck", "n"), True)

    # 3. ZWROTY
    zwroty = {}
    for w in wpisy:
        if len(w.czesci) == 1:
            for t in w.czesci[0]:
                zwroty[t] = max(w.poziom, zwroty.get(t, 0))
    c.dodaj(c.ciagi([(ciag(t), zaznacz(t, p)) for t, p in zwroty.items()], klasy(n="n")), 6, True)

    # 4. WYPEŁNIENIE i 5. SPRZĄTANIE
    for p in POZIOMY:
        rozlej(p)
    odstepy = [widoczne[" ", p, "m"] for p in POZIOMY]
    po_spacji = {widoczne[z, p, k]: widoczne[z, p, k.upper()] for z in baza for p in POZIOMY for k in "me" if z != " "}
    c.dodaj([c.kontekst([odstepy], [po_spacji], [], c.zamiana(po_spacji))], 6, True)
    c.zamiana(dict.fromkeys(odstepy, baza[" "]), True)
    c.zamiana({glify[z, f, "n"]: baza[z] for z, f in znaki if f != "x"}, True)
    return c, len(zwroty), sum(len(a) * len(b) for (_, b), a in schematy.items())


def zapisz(c):
    f = c.font
    f.setGlyphOrder(c.kolejnosc)
    f["glyf"].glyphOrder = c.kolejnosc
    f["maxp"].numGlyphs = len(c.kolejnosc)
    for tabela in f["cmap"].tables:
        if tabela.isUnicode():
            tabela.cmap[0x202F] = c.cmap[0x202F]

    # calt idzie przed funkcjami Space Grotesk; „liga” i style zlepiałyby litery zwrotów.
    gsub = f["GSUB"].table
    n = len(c.lookupy)
    for lookup in gsub.LookupList.Lookup:
        for st in lookup.SubTable:
            for rekord in rekordy(st):
                rekord.LookupListIndex += n
    gsub.LookupList.Lookup = c.lookupy + gsub.LookupList.Lookup
    gsub.LookupList.LookupCount = len(gsub.LookupList.Lookup)
    for fr in gsub.FeatureList.FeatureRecord:
        fr.Feature.LookupListIndex = [i + n for i in fr.Feature.LookupListIndex]
    for fr in gsub.FeatureList.FeatureRecord:
        if fr.FeatureTag == "liga":
            fr.FeatureTag = "dlig"
    calt = ot.FeatureRecord()
    calt.FeatureTag, calt.Feature = "calt", ot.Feature()
    calt.Feature.FeatureParams = None
    calt.Feature.LookupListIndex, calt.Feature.LookupCount = c.kolejka, len(c.kolejka)
    gsub.FeatureList.FeatureRecord.append(calt)
    nr = len(gsub.FeatureList.FeatureRecord) - 1
    for s in gsub.ScriptList.ScriptRecord:
        for jezyk in [s.Script.DefaultLangSys] + [j.LangSys for j in s.Script.LangSysRecord]:
            jezyk.FeatureIndex.append(nr)
            jezyk.FeatureCount = len(jezyk.FeatureIndex)

    f["CPAL"] = buildCPAL([[(r / 255, g / 255, b / 255, a) for r, g, b, a in KOLORY]])
    f["COLR"] = buildCOLR(c.warstwy, version=0, glyphMap=f.getReverseGlyphMap())

    nazwy = f["name"]
    prawa = nazwy.getDebugName(0)
    nazwy.names = []
    for nr, tekst in {
        0: f"Copyright 2026 Youlius. {prawa}",
        1: "Wodolej",
        2: "Regular",
        3: f"{WERSJA};YOUL;Wodolej-Regular",
        4: "Wodolej Regular",
        5: f"Version {WERSJA}",
        6: "Wodolej-Regular",
        8: "Youlius",
        9: "Youlius; Space Grotesk: Florian Karsten",
        10: "Czcionka, która zakreśla typowe zwroty AI w polskich tekstach. Litery: Space Grotesk.",
        13: "This Font Software is licensed under the SIL Open Font License, Version 1.1.",
        14: "https://openfontlicense.org",
    }.items():
        nazwy.setName(tekst, nr, 3, 1, 0x409)
    f["head"].fontRevision = float(WERSJA)
    f["OS/2"].achVendID = "YOUL"
    f["OS/2"].usWeightClass = 400
    f["OS/2"].fsSelection = (f["OS/2"].fsSelection & ~0x21) | 0x40
    f["post"].formatType = 3.0  # bez nazw glifów, czcionka jest dużo mniejsza
    for tabela in ("STAT", "DSIG", "fvar", "avar", "HVAR"):
        if tabela in f:
            del f[tabela]

    WYNIK.mkdir(exist_ok=True)
    f.save(WYNIK / "Wodolej-Regular.ttf")
    f.flavor = "woff2"
    f.save(WYNIK / "Wodolej-Regular.woff2")


def dane_strony(wpisy):
    """strona/zwroty.js: te same zwroty jako wyrażenia regularne dla strony."""
    s = Szukacz(wpisy)
    wpisy = sorted(wpisy, key=lambda w: -w.poziom)
    dane = {
        "zwroty": s.wzor.pattern,
        "schematy": [[a.pattern, b.pattern] for _, a, b in s.schematy],
        "wpisy": [[w.poziom, w.grupa, w.zwrot, w.ai, w.ludzie, *map(regex, w.czesci)] for w in wpisy],
    }
    tekst = json.dumps(dane, ensure_ascii=False, separators=(",", ":")).replace("\u00a0", "\\u00a0").replace("\u202f", "\\u202f")
    (KATALOG.parent / "strona" / "zwroty.js").write_text(f"globalThis.ZWROTY = {tekst};\n", encoding="utf-8", newline="\n")


def rekordy(podtabela):
    """Wszystkie odwołania do innych lookupów w podtabeli kontekstowej."""
    if isinstance(podtabela, ot.SubstLookupRecord):
        yield podtabela
    elif isinstance(podtabela, list):
        for x in podtabela:
            yield from rekordy(x)
    elif hasattr(podtabela, "__dict__") and type(podtabela).__name__.startswith(("Chain", "Context", "Sub")):
        for x in vars(podtabela).values():
            yield from rekordy(x)


if __name__ == "__main__":
    lista = wczytaj()
    czcionka, zwrotow, schematow = buduj(lista)
    zapisz(czcionka)
    dane_strony(lista)
    print(f"Zwrotów: {zwrotow}, połączeń w schematach: {schematow}, glifów: {len(czcionka.kolejnosc)}")
    for plik in sorted(WYNIK.glob("Wodolej-*")):
        print(f"{plik.name}: {plik.stat().st_size / 1024:.0f} kB")
