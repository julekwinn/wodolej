# Ponytail: The Lazy Senior Dev Ruleset
Before writing any code, stop at the first rung that holds:
1. Does this need to exist? -> no: skip it (YAGNI)
2. Already in this codebase? -> reuse it, don't rewrite
3. Stdlib does it? -> use it
4. Native platform feature? -> use it
5. Installed dependency? -> use it
6. One line? -> one line
7. Only then: the minimum that works

Lazy, not negligent: trust-boundary validation, data-loss handling, security, and accessibility are never on the chopping block.

## Wodolej

- Teksty i nazwy w kodzie po polsku, prostym językiem. Commity po angielsku, bez stopki współautora AI.
- `sources/zwroty.tsv` to jedyne źródło prawdy. `fonts/` i `strona/zwroty.js` tworzy `sources/build.py`, więc nie poprawiasz ich ręcznie, tylko budujesz i commitujesz razem z listą.
- Zwrot trafia na listę, gdy ma policzoną częstość u AI i u ludzi. Czerwony: ostrożny iloraz co najmniej 15 i u ludzi najwyżej 2 na milion słów, żółty od 6, niebieski od 3. Przeczucie nie wystarcza: „nie tylko…, ale także” wypadło, bo ludzie używają go prawie tak samo często.
- Zbiór B Śmigla i `tests/nowe-modele.jsonl` służą tylko do testu. Nie dobierasz do nich zwrotów ani poziomów.
- Po zmianie: `python sources/build.py`, `python -m pytest`, `python tests/benchmark.py` i nowe liczby w README.
- Strona to `index.html` i `strona/`. Nic nie wysyła na zewnątrz (pilnuje tego Content-Security-Policy), a wklejony HTML przepisuje od zera funkcja `oczysc` w `strona/edytor.js`.
- Zbiorów tekstów nie wrzucasz do repozytorium.
