"""python -m pytest"""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import uharfbuzz as hb
from fontTools.ttLib import TTFont

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "sources"))
from zwroty import Szukacz, klucz, rozwin, wczytaj  # noqa: E402

WPISY = wczytaj()
SZUKACZ = Szukacz(WPISY)
PLIK = REPO / "fonts" / "Wodolej-Regular.ttf"
CZCIONKA = TTFont(PLIK)
NOWE = [json.loads(w)["tekst"] for w in open(REPO / "tests" / "nowe-modele.jsonl", encoding="utf-8")]

# Zwrot, sam i w zdaniu, wielkimi literami i z twardą spacją.
DOSLOWNE = [c for w in WPISY if len(w.czesci) == 1 for c in w.czesci[0]]
W_ZDANIU = [f"Tak{c} i nic." if c[0] in " ," else f"A „{c}” i nic." for c in DOSLOWNE]
SCHEMATY = [f"Mówię, {a} coś zupełnie innego{b}." for w in WPISY if len(w.czesci) == 2 for a in w.czesci[0] for b in w.czesci[1]]


def poziomy_czcionki():
    """numer glifu → poziom koloru (0, gdy glif jest zwykły)"""
    warstwy = CZCIONKA["COLR"].ColorLayers
    return {CZCIONKA.getGlyphID(g): min(w.colorID for w in ww) + 1 for g, ww in warstwy.items()}


POZIOMY = poziomy_czcionki()
HB = hb.Font(hb.Face(hb.Blob.from_file_path(str(PLIK))))


def czcionka(tekst):
    """Poziom koloru pod każdym znakiem, tak jak narysuje go czcionka."""
    bufor = hb.Buffer()
    bufor.add_str(tekst)
    bufor.guess_segment_properties()
    hb.shape(HB, bufor)
    wynik = [0] * len(tekst)
    for g in bufor.glyph_infos:
        wynik[g.cluster] = POZIOMY.get(g.codepoint, 0)
    return wynik


def wzorzec(tekst):
    """To samo według listy. Spacja nie ma koloru: maluje ją litera, która stoi za nią."""
    wynik = [0] * len(tekst)
    for start, koniec, wpis in SZUKACZ.szukaj(tekst):
        for i in range(start, koniec):
            wynik[i] = 0 if tekst[i] in " \u00a0" else wpis.poziom
    return wynik


def zaznaczone(tekst):
    return [klucz(tekst[a:b]) for a, b, _ in SZUKACZ.szukaj(tekst)]


@pytest.mark.parametrize(
    "tekst, zwroty",
    [
        ("Komunikacja odgrywa kluczową rolę.", ["odgrywa kluczową rolę"]),
        ("PODSUMOWUJĄC, WARTO PAMIĘTAĆ, ŻE", ["podsumowując,", "warto pamiętać, że"]),
        ("Upewnij\u00a0się, że działa.", ["upewnij się, że"]),
        ("To nie jest hobby. To styl życia.", ["to nie jest", "to"]),
        ("Szli dalej, podkreślając swoje racje.", ["podkreślając"]),
        ("**Ważne**", ["**", "**"]),
        # granice słów: to są inne słowa
        ("Przekluczową rolę pominął.", []),
        ("Skupienie się na", []),
        # luka nie przechodzi przez koniec zdania ani wiersza
        ("To nie jest hobby.\nTo styl życia.", []),
        ("Jeśli chcesz, przyjdź. Jutro mogę.", []),
        # ozdobny przerywnik to nie pogrubienie
        ("***", []),
        # zwroty, które ludzie piszą równie często
        ("Zarówno rano, jak i wieczorem, nie tylko w domu, ale także w pracy.", []),
        ("Byłem wczoraj u babci i zjadłem dwa talerze rosołu.", []),
    ],
)
def test_co_zaznacza(tekst, zwroty):
    assert zaznaczone(tekst) == zwroty


def test_pewniejszy_schemat_wygrywa():
    znalezione = SZUKACZ.szukaj("To nie tylko wygoda, ale też wyzwanie.")
    assert [(a, b, w.poziom) for a, b, w in znalezione] == [(0, 12, 2), (21, 24, 2)]


def test_zapis_listy():
    assert rozwin("(ma|mają) [bardzo ]duże") == ("ma bardzo duże", "ma duże", "mają bardzo duże", "mają duże")
    assert rozwin(r"\[Imię\]") == ("[imię]",)
    assert rozwin(r"\u202f") == ("\u202f",)
    with pytest.raises(ValueError):
        rozwin("(ma|mają")


def test_czcionka_zaznacza_to_samo_co_lista():
    znane = CZCIONKA.getBestCmap()
    akapity = [a for t in NOWE for a in t.split("\n")]
    teksty = DOSLOWNE + W_ZDANIU + [t.upper() for t in W_ZDANIU] + SCHEMATY
    teksty += ["".join(z if ord(z) in znane else "?" for z in a) for a in akapity if a]
    rozne = [t for t in teksty if czcionka(t) != wzorzec(t)]
    assert not rozne, rozne[:5]


def test_kazdy_zwrot_ma_kolor():
    assert not [t for t in DOSLOWNE if t != "***" and not any(czcionka(t))]


@pytest.mark.skipif(not shutil.which("node"), reason="brak Node.js")
def test_strona_zaznacza_to_samo_co_lista():
    teksty = W_ZDANIU + SCHEMATY + NOWE
    kod = """
        require("./strona/zwroty.js"); require("./strona/szukacz.js");
        const teksty = JSON.parse(require("fs").readFileSync(0, "utf8"));
        console.log(JSON.stringify(teksty.map((t) => szukaj(t).map((z) => [z.start, z.koniec, z.wpis.zwrot]))));
    """
    wynik = subprocess.run(["node", "-e", kod], input=json.dumps(teksty), capture_output=True, encoding="utf-8", cwd=REPO, check=True)
    # Python liczy znaki, JavaScript jednostki UTF-16, więc emoji zamieniamy na dwa znaki.
    for tekst, strona in zip(teksty, json.loads(wynik.stdout), strict=True):
        utf16 = "".join(z if ord(z) < 0x10000 else "??" for z in tekst)
        assert [[a, b, w.zwrot] for a, b, w in SZUKACZ.szukaj(utf16)] == strona


def test_plik_czcionki():
    nazwy = CZCIONKA["name"]
    assert nazwy.getDebugName(1) == "Wodolej"
    assert "Space Grotesk Project Authors" in nazwy.getDebugName(0)
    assert CZCIONKA["OS/2"].fsType == 0
    assert {"COLR", "CPAL", "GSUB"} <= set(CZCIONKA.keys())
