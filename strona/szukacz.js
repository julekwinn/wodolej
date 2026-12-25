// Znajduje w tekście to samo, co zaznacza czcionka. Odpowiednik klasy Szukacz z sources/zwroty.py.

globalThis.szukaj = (() => {
  const { zwroty, schematy, wpisy } = globalThis.ZWROTY;
  const re = (wzor, flagi = "giu") => new RegExp(wzor, flagi);
  const wzorZwrotow = re(zwroty);
  const pary = schematy.map(([a, b]) => [re(a), re(b), b]);
  const lista = wpisy.map(([poziom, grupa, zwrot, ai, ludzie, a, b]) => ({ poziom, grupa, zwrot, ai, ludzie, b, caly: re(`^(?:${a})$`, "iu") }));
  const wpis = (tekst, druga) => lista.find((w) => w.b === druga && w.caly.test(tekst));
  const poczatek = (m) => m.index + Math.max(0, m[0].search(/[^ ,.–]/));

  function dopasujSchemat(tekst, a, b, druga) {
    const pierwsze = [...tekst.matchAll(a)];
    if (!pierwsze.length) return [];
    const razem = (x, y) => !/[.!?\n]/.test(tekst.slice(x, y));
    const koniec = (m) => m.index + m[0].length;
    const przed = (i) => pierwsze.findLast((m) => koniec(m) <= i);
    const drugie = [];
    b.lastIndex = koniec(pierwsze[0]);
    for (let m; (m = b.exec(tekst)); ) {
      const p = przed(m.index);
      const wolne = !pierwsze.some((x) => koniec(x) > m.index && koniec(x) <= koniec(m));
      if (p && wolne && razem(koniec(p), m.index)) drugie.push([m, wpis(p[0], druga), poczatek(p), koniec(m)]);
      else b.lastIndex = m.index + 1;
    }
    const zamkniete = pierwsze.flatMap((m) => {
      const nast = drugie.find(([d]) => d.index >= koniec(m));
      if (!nast || !razem(koniec(m), nast[0].index) || drugie.some(([d]) => d.index >= m.index && d.index < koniec(m))) return [];
      return [[m, wpis(m[0], druga), poczatek(m), nast[3]]];
    });
    return [...zamkniete, ...drugie];
  }

  return (tekst) => {
    const wynik = [];
    // od–do to cały zwrot, a w schemacie obie części razem z tym, co między nimi
    const dodaj = (m, wpis, od = poczatek(m), po = m.index + m[0].length) => wynik.push({ start: poczatek(m), koniec: m.index + m[0].length, od, do: po, wpis });
    for (const [a, b, druga] of pary) {
      for (const [m, ...reszta] of dopasujSchemat(tekst, a, b, druga)) {
        dodaj(m, ...reszta);
        tekst = tekst.slice(0, m.index) + "\n".repeat(m[0].length) + tekst.slice(m.index + m[0].length);
      }
    }
    for (const m of tekst.matchAll(wzorZwrotow)) {
      const w = wpis(m[0]);
      if (w.poziom) dodaj(m, w);
    }
    return wynik.sort((x, y) => x.start - y.start);
  };
})();
