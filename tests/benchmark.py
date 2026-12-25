"""Sprawdza listę na tekstach, których nie widziała przy powstawaniu.

    python tests/benchmark.py

1. Śmigiel, zbiór testowy B: 18 432 krótkie fragmenty, połowa od ludzi, połowa od modeli
   (Strebeyko i in., LREC 2026, https://doi.org/10.5281/zenodo.18919631, CC BY 4.0).
   Pliki pobierają się same do tests/dane (12 MB).
2. nowe-modele.jsonl: 60 tekstów na 20 zwykłych próśb, napisanych w grudniu 2026 r.
"""

import json
import re
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from urllib.request import urlretrieve

TUTAJ = Path(__file__).resolve().parent
sys.path.insert(0, str(TUTAJ.parent / "sources"))
from zwroty import Szukacz, wczytaj  # noqa: E402

ZENODO = "https://zenodo.org/records/18919631/files/"
FORMATOWANIE = "ślady po kopiowaniu"
szukacz = None


def smigiel():
    (TUTAJ / "dane").mkdir(exist_ok=True)
    pliki = []
    for koncowka in ("txt", "key", "meta"):
        plik = TUTAJ / "dane" / f"testB.{koncowka}"
        if not plik.exists():
            urlretrieve(ZENODO + plik.name, plik)
        pliki.append(plik.read_text(encoding="utf-8").split("\n"))
    for tekst, klucz, opis in zip(*pliki):
        if klucz:
            yield "AI" if klucz == "1" else "ludzie", opis.split("\t")[1], tekst


def policz(tekst):
    """(słowa, zaznaczenia poziomu 1, 2, 3 bez formatowania, zaznaczone formatowanie)"""
    global szukacz
    szukacz = szukacz or Szukacz(wczytaj())
    ile = [len(re.findall(r"\w+", tekst)), 0, 0, 0, 0]
    for _, _, wpis in szukacz.szukaj(tekst):
        ile[4 if wpis.grupa == FORMATOWANIE else wpis.poziom] += 1
    return ile


def wiersz(nazwa, wyniki):
    slowa = sum(w[0] for w in wyniki) / 100
    na_sto = [sum(w[i] for w in wyniki) / slowa for i in (3, 2, 1)]
    trafione = sum(any(w[1:]) for w in wyniki) / len(wyniki)
    print(f"| {nazwa} | {len(wyniki)} | {' | '.join(f'{x:.2f}' for x in na_sto)} | {sum(na_sto):.2f} | {trafione:.0%} |")
    return sum(na_sto), trafione


def tabela(tytul):
    print(f"\n{tytul}\n\n| teksty | ile | czerwone | żółte | niebieskie | razem na 100 słów | tekstów z kolorem |")
    print("| --- | ---: | ---: | ---: | ---: | ---: | ---: |")


def main():
    dane = list(smigiel())
    nowe = [json.loads(w) for w in open(TUTAJ / "nowe-modele.jsonl", encoding="utf-8")]
    with ProcessPoolExecutor() as procesy:
        wyniki = list(procesy.map(policz, [d[2] for d in dane] + [n["tekst"] for n in nowe], chunksize=200))

    grupy, modele, dlugosci = defaultdict(list), defaultdict(list), defaultdict(list)
    for (kto, model, _), w in zip(dane, wyniki):
        grupy[kto].append(w)
        modele[model].append(w)
        dlugosci[next(g for g in (50, 100, 200, 10**6) if w[0] < g), kto].append(w)

    tabela("Śmigiel, zbiór B")
    ai, wykryte = wiersz("AI", grupy["AI"])
    ludzie, falszywe = wiersz("ludzie", grupy["ludzie"])
    print(f"\nAI ma {ai / ludzie:.1f} raza więcej zaznaczeń niż ludzie.")
    print(f"Reguła „jest kolor, więc AI”: trafność {(wykryte + 1 - falszywe) / 2:.1%}.")

    tabela("Śmigiel według długości fragmentu")
    for (gora, kto), w in sorted(dlugosci.items()):
        wiersz(f"{kto}, {'od 200' if gora > 200 else f'do {gora}'} słów", w)

    tabela("Śmigiel według modelu")
    for model, w in sorted(modele.items()):
        if model != "human":
            wiersz(model, w)

    tabela("Nowe modele, bez formatowania")
    for model in dict.fromkeys(n["model"] for n in nowe):
        wiersz(model, [w[:4] for n, w in zip(nowe, wyniki[len(dane):]) if n["model"] == model])
    tabela("Nowe modele, z formatowaniem (ostatnia kolumna)")
    for model in dict.fromkeys(n["model"] for n in nowe):
        wiersz(model, [w for n, w in zip(nowe, wyniki[len(dane):]) if n["model"] == model])


if __name__ == "__main__":
    main()
