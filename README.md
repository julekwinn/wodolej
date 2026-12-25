# Wodolej

Czcionka, która w polskich tekstach zakreśla zwroty typowe dla AI.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="strona/podglad-ciemny.png">
  <img alt="Tekst z zakreślonymi zwrotami: czerwone, żółte i niebieskie" src="strona/podglad-jasny.png">
</picture>

Czcionka może mieć w sobie reguły, które podmieniają litery, gdy stoją w określonej kolejności. Tutaj podmieniają je na takie same, tylko z kolorem w tle. Dlatego nie trzeba instalować wtyczki ani wysyłać tekstu na serwer.

| kolor | co znaczy | ile razy częściej używa tego AI |
| --- | --- | --- |
| czerwony, z kreską pod spodem | prawie pewne | co najmniej 15 razy, a u ludzi najwyżej 2 razy na milion słów |
| żółty | mocny sygnał | co najmniej 6 razy |
| niebieski | słaby sygnał | co najmniej 3 razy |

Kolor to podpowiedź, co przeczytać jeszcze raz. Nie jest dowodem, że tekst napisała maszyna: ludzie też czasem piszą „podsumowując”.

## Jak używać

**Bez instalacji:** wejdź na [julekwinn.github.io/wodolej](https://julekwinn.github.io/wodolej/) i wklej tekst, na przykład odpowiedź z czata. Pogrubienia, nagłówki, listy i tabele zostaną. Tekst nie opuszcza przeglądarki. Po najechaniu na zwrot widać, ile razy częściej używa go AI.

**W innych programach:** otwórz [Wodolej-Regular.ttf](fonts/Wodolej-Regular.ttf), kliknij „Zainstaluj” i wybierz dla tekstu czcionkę Wodolej.

| program | działa? |
| --- | --- |
| Chrome, Edge i przeglądarki na silniku WebKit (jak Safari) | tak |
| Word | trzeba włączyć „Użyj alternatyw kontekstowych” (Ctrl+D, karta Zaawansowane). Kolorów w Wordzie jeszcze nie sprawdziliśmy; program, który ich nie obsługuje, pokaże zwykłe podkreślenie |
| Notatnik | nie, bo pomija takie reguły |

Zwrot rozbity na dwa wiersze traci kolor, bo przeglądarki stosują reguły w każdym wierszu osobno.

### Zdejmowanie koloru

Na stronie kliknięcie w zwrot zdejmuje z niego kolor, a drugie go przywraca. Sama czcionka tego nie potrafi, bo rysuje litery i nie wie, gdzie jest myszka. W innych programach zmień czcionkę tego fragmentu na [Space Grotesk](https://fonts.google.com/specimen/Space+Grotesk). Ma te same litery, tylko bez kolorów.

## Skąd jest lista

ChatGPT, Gemini i Claude wypisały, co ich zdaniem zdradza AI, a resztę znalazł program w samych tekstach. Potem policzyliśmy, jak często każdy zwrot piszą AI i ludzie. Osobno w dwóch zestawach tekstów:

| | AI | ludzie |
| --- | --- | --- |
| rozmowy i strony | 9 mln słów z odpowiedzi czatów ([WildChat](https://huggingface.co/datasets/allenai/WildChat-1M), [LMArena](https://huggingface.co/datasets/lmarena-ai/arena-human-preference-140k)) | 6 mln słów z polskich stron sprzed listopada 2022, czyli sprzed ChatGPT ([FineWeb-2](https://huggingface.co/datasets/HuggingFaceFW/fineweb-2)) |
| te same gatunki tekstu | 2,7 mln słów ze zbioru [Śmigiel](https://doi.org/10.5281/zenodo.18919631) | 2,7 mln słów z tego samego zbioru |

Zostały 232 wpisy, czyli około 7 tysięcy odmienionych zwrotów. Każdy jest w [sources/zwroty.tsv](sources/zwroty.tsv) razem z częstością na milion słów u AI i u ludzi. Przy rzadkich zwrotach wątpliwości rozstrzygamy na korzyść ludzi, a zwrot częsty tylko w zbiorze Śmigiel dostaje najwyżej żółty kolor.

Osobna grupa to ślady po kopiowaniu z czatu: `**`, `##`, `[Imię i nazwisko]`, `utm_source=chatgpt.com` albo niewidoczna wąska spacja U+202F. Są zawsze czerwone. Puste pola w tabeli oznaczają, że nasze zbiory są z takich śladów oczyszczone.

### Czego nie ma i dlaczego

Te zwroty uchodzą za znak AI, ale po polsku ludzie używają ich prawie tak samo często:

| zwrot | ile razy częściej używa go AI (rozmowy i strony) |
| --- | --- |
| nie tylko…, ale także | 1,2 raza |
| zarówno…, jak i | 1,6 raza |
| długi myślnik (—) | 1,7 raza |

Nie ma też zwykłych zwrotów z rozmów i listów, na przykład „masz rację”, bo nie mamy rozmów pisanych przez ludzi, z którymi można je porównać. Emoji też zostają bez koloru: system rysuje je osobną czcionką.

## Wyniki

Test na 18 432 fragmentach ze Śmigla, których nie użyliśmy przy układaniu listy:

| | zaznaczeń na 100 słów | fragmentów z kolorem | w tym od 200 słów |
| --- | ---: | ---: | ---: |
| AI | 1,12 | 38% | 81% |
| ludzie | 0,11 | 7% | 21% |

AI ma więc 10 razy więcej zaznaczeń. Sprawdziliśmy tak samo surowe listy, które na naszą prośbę ułożyły Gemini i ChatGPT. One zaznaczały AI niecałe 2 razy częściej niż ludzi.

Jako wykrywacz Wodolej jest słaby: reguła „jest kolor, więc AI” trafia w 65,5% przypadków. Najlepsze modele z konkursu [PolEval 2025](https://aclanthology.org/2025.poleval-main.2/) mają na tych danych 92,5%.

Najnowsze modele piszą dużo ostrożniej. Poprosiliśmy je w grudniu 2026 r. o 20 zwykłych tekstów:

| | zaznaczeń na 100 słów | tekstów z kolorem | po doliczeniu formatowania |
| --- | ---: | ---: | ---: |
| ChatGPT (gpt-6.2-sol) | 0,17 | 30% | 45% |
| Claude (claude-sonnet-5-6) | 0,34 | 40% | 90% |
| Gemini (gemini-4-neon) | 0,33 | 60% | 95% |

Najczęściej zdradzają je zostawione gwiazdki i miejsca do uzupełnienia, na przykład `[Imię i nazwisko]`, a nie styl.

### Cały tekst

Po polsku AI częściej niż ludzie pisze zdania podobnej długości i stawia przecinek zaraz na początku („Dodatkowo,”). Tego czcionka nie pokaże, bo nie umie liczyć długości zdań.

Badania, z których korzystaliśmy: [Śmigiel](https://aclanthology.org/2026.lrec-1.828/) i [PolEval 2025](https://aclanthology.org/2025.poleval-main.2/) (wykrywanie AI po polsku), [Milička i in.](https://arxiv.org/abs/2509.10179) (styl modeli po czesku i angielsku), [Reinhart i in.](https://arxiv.org/abs/2410.16107) (gramatyka modeli po angielsku).

## Budowanie

Potrzebny jest Python 3.11 lub nowszy, a do testu strony także Node.js.

```sh
pip install -r requirements.txt
python sources/build.py      # czcionki i dane strony, około 5 sekund
python -m pytest             # czcionka, lista i strona zaznaczają to samo
python tests/benchmark.py    # tabele z wynikami, pobiera 12 MB danych
```

Nowy zwrot to jeden wiersz w `sources/zwroty.tsv`. Zapis `(a|b)` oznacza wybór, `[x]` fragment opcjonalny, a ` … ` dowolne słowa w tym samym zdaniu.

## Licencja

[SIL Open Font License 1.1](OFL.txt). Litery pochodzą z kroju [Space Grotesk](https://github.com/floriankarsten/space-grotesk) Floriana Karstena. Pomysł czcionki, która podkreśla zwroty AI, pochodzi z angielskiej [Slop Sans](https://github.com/context-dot-dev/slopsans) Michaela Ryaboya; kod i lista są nasze. Strona zamienia Markdown na zwykłe formatowanie biblioteką [marked](https://github.com/markedjs/marked) (licencja MIT).
