// Edytor na stronie: wkleja tekst z czata z formatowaniem, zakreśla zwroty i pozwala je odznaczać.

const $ = (id) => document.getElementById(id);
const pole = $("tekst"), kolory = $("kolory"), dymek = $("dymek");
const zbior = (napis) => new Set(napis.split(" "));

const PRZYKLAD = `Praca zdalna to nie tylko wygoda, ale też wyzwanie. **Kluczową rolę** odgrywa komunikacja, a efektywność zależy od wielu czynników, takich jak rytm dnia czy miejsce do pracy.

- Upewnij się, że masz stałe godziny.
- Skup się na najważniejszych zadaniach.
- Warto pamiętać, że przerwy mogą pomóc w utrzymaniu uwagi.

Podsumowując, dobry plan dnia przyczynia się do lepszych wyników. Jeśli chcesz, mogę rozpisać to krok po kroku.

Kliknij zakreślony zwrot, żeby go odznaczyć. Gdy wkleisz swój tekst, ten przykład zniknie.`;

// --- wklejanie -------------------------------------------------------------

// Bez bloków kodu z wcięć i bez surowego HTML-a, bo to ma być tekst, a nie program.
marked.use({ gfm: true, breaks: true, tokenizer: { code() {}, html() {}, tag() {} } });

const MARKDOWN = /\*\*\S|^ {0,3}(#{1,6} |```|\|.+\|)|\[[^\]\n]+\]\(\S+\)/m;
const BLOKI = zbior("P DIV H1 H2 H3 H4 H5 H6 UL OL LI BLOCKQUOTE PRE HR TABLE TBODY THEAD TR TD TH SECTION ARTICLE MAIN BODY");
const ZOSTAJA = zbior("P H1 H2 H3 H4 UL OL LI BLOCKQUOTE PRE HR TABLE TR TD TH BR B I S CODE A");
const ZAMIANY = { STRONG: "B", EM: "I", DEL: "S", H5: "H4", H6: "H4" };
const POMIJANE = zbior("SCRIPT STYLE HEAD TITLE TEMPLATE BUTTON NOSCRIPT SVG");

// Przepisuje HTML od zera: tylko znane znaczniki, bez stylów i atrybutów (oprócz adresu linku i numeru listy).
function oczysc(html) {
  const wynik = document.createElement("div");
  (function przepisz(skad, dokad, kod) {
    for (const n of skad.childNodes) {
      if (n.nodeType === Node.TEXT_NODE) {
        let t = kod ? n.data : n.data.replace(/[ \t\r\n]+/g, " ");
        if (!kod && BLOKI.has(skad.tagName)) {
          if (!n.previousSibling || BLOKI.has(n.previousSibling.tagName) || n.previousSibling.tagName === "BR") t = t.trimStart();
          if (!n.nextSibling || BLOKI.has(n.nextSibling.tagName)) t = t.trimEnd();
        }
        if (t) dokad.append(t);
        continue;
      }
      if (n.nodeType !== Node.ELEMENT_NODE || POMIJANE.has(n.tagName.toUpperCase())) continue;
      let nazwa = ZAMIANY[n.tagName] ?? n.tagName;
      const grubosc = n.style.fontWeight;
      if (nazwa === "B" && /^(normal|400)$/.test(grubosc)) nazwa = "SPAN"; // tak zaczyna się tekst z Dokumentów Google
      if (nazwa === "SPAN" && /^(bold|[6-9]00)$/.test(grubosc)) nazwa = "B";
      if (nazwa === "DIV" && ![...n.children].some((d) => BLOKI.has(d.tagName))) nazwa = "P";
      let cel = dokad;
      if (ZOSTAJA.has(nazwa)) {
        cel = document.createElement(nazwa);
        if (nazwa === "A" && /^(https?|mailto):/i.test(n.getAttribute("href"))) cel.href = n.getAttribute("href");
        if (nazwa === "OL" && n.start > 1) cel.start = n.start;
        dokad.append(cel);
      }
      przepisz(n, cel, kod || nazwa === "PRE");
    }
  })(new DOMParser().parseFromString(html, "text/html").body, wynik, false);
  return wynik.innerHTML;
}

const zMarkdowna = (tekst) => oczysc(marked.parse(tekst));

function zeSchowka(dane) {
  const tekst = dane.getData("text/plain"), html = dane.getData("text/html");
  return html && !MARKDOWN.test(tekst) ? oczysc(html) : zMarkdowna(tekst);
}

// Przez polecenie przeglądarki, żeby działało Ctrl+Z.
function wstaw(html, zamiastWszystkiego) {
  pole.focus();
  if (zamiastWszystkiego) {
    getSelection().selectAllChildren(pole);
    document.execCommand("delete");
  }
  if (html) document.execCommand("insertHTML", false, html);
}

// --- kolory ----------------------------------------------------------------

let tekst = "", przyklad = "", wezly = [], zwroty = [];
let odznaczone = []; // [od, do] w tekście

// Tekst widoczny na stronie i to, od którego znaku zaczyna się każdy węzeł.
function zbierz(korzen) {
  const wezly = [];
  let t = "";
  (function idz(n) {
    if (n.nodeType === Node.TEXT_NODE) {
      wezly.push([t.length, n]);
      t += n.data;
    } else if (n.tagName === "BR") {
      t += "\n";
    } else {
      const blok = BLOKI.has(n.tagName);
      if (blok && t && !t.endsWith("\n")) t += "\n";
      n.childNodes.forEach(idz);
      if (blok && !t.endsWith("\n")) t += "\n";
    }
  })(korzen);
  return [t, wezly];
}

// Po każdej zmianie odznaczone zwroty przesuwają się razem z tekstem. Zmieniony zwrot sprawdzamy od nowa.
function przesun(stary, nowy) {
  const max = Math.min(stary.length, nowy.length), roznica = nowy.length - stary.length;
  let p = 0, k = 0;
  while (p < max && stary[p] === nowy[p]) p++;
  while (k < max - p && stary.at(-1 - k) === nowy.at(-1 - k)) k++;
  odznaczone = odznaczone.flatMap(([a, b]) => (b <= p ? [[a, b]] : a >= stary.length - k ? [[a + roznica, b + roznica]] : []));
}

function rysuj() {
  const stary = tekst;
  [tekst, wezly] = zbierz(pole);
  przesun(stary, tekst);
  const ile = [0, new Set(), new Set(), new Set()];
  zwroty = szukaj(tekst).map((z) => {
    const cicho = odznaczone.some(([a, b]) => a === z.od && b === z.do);
    if (!cicho) ile[z.wpis.poziom].add(z.od);
    return { ...z, cicho };
  });
  maluj();
  for (const p of [1, 2, 3]) $("n" + p).textContent = ile[p].size;
  pole.classList.toggle("pusty", !tekst.trim());
  $("wroc").hidden = !odznaczone.length;
  $("czysc").textContent = tekst.trim() ? "Wyczyść" : "Wstaw przykład";
}

// Prostokąty pod słowami każdego zwrotu; słowa z jednego wiersza dostają wspólny.
function maluj() {
  const { left, top } = kolory.getBoundingClientRect(), zakres = document.createRange(), paski = [];
  let i = 0;
  for (const zwrot of zwroty) {
    while (wezly[i][0] + wezly[i][1].length <= zwrot.start) i++;
    let pasek = null;
    for (let j = i; j < wezly.length && wezly[j][0] < zwrot.koniec; j++) {
      const [od, wezel] = wezly[j], poczatek = Math.max(od, zwrot.start);
      for (const slowo of tekst.slice(poczatek, Math.min(od + wezel.length, zwrot.koniec)).matchAll(/[^ \u00a0\n]+/g)) {
        zakres.setStart(wezel, poczatek - od + slowo.index);
        zakres.setEnd(wezel, poczatek - od + slowo.index + slowo[0].length);
        for (const r of zakres.getClientRects()) {
          if (pasek && r.top < (pasek.top + pasek.bottom) / 2 && r.left >= pasek.left) pasek.right = Math.max(pasek.right, r.right);
          else paski.push((pasek = { zwrot, left: r.left, top: r.top, right: r.right, bottom: r.bottom }));
        }
      }
    }
  }
  kolory.replaceChildren(...paski.map((p) => {
    const i = document.createElement("i");
    i.className = p.zwrot.cicho ? "odznaczony" : "p" + p.zwrot.wpis.poziom;
    i.style.cssText = `left:${p.left - left - 2}px;top:${p.top - top}px;width:${p.right - p.left + 4}px;height:${p.bottom - p.top}px`;
    i.zwrot = p.zwrot;
    return i;
  }));
}

// --- myszka ----------------------------------------------------------------

const podMyszka = ({ clientX: x, clientY: y }) =>
  [...kolory.children].find((p) => {
    const r = p.getBoundingClientRect();
    return x >= r.left && x <= r.right && y >= r.top && y <= r.bottom;
  })?.zwrot;

function opis({ cicho, wpis: { ai, ludzie } }) {
  if (cicho) return "Odznaczone. Kliknij, żeby przywrócić.";
  if (!ai) return "Ślad po skopiowaniu z czatu AI.";
  return ludzie ? `AI pisze tak ${Math.round(ai / ludzie)} razy częściej niż ludzie.` : "Ludzie prawie nigdy tak nie piszą.";
}

function pokaz(e, z) {
  pole.classList.toggle("trafiony", !!z);
  dymek.hidden = !z;
  if (!z) return;
  dymek.textContent = opis(z);
  dymek.style.left = Math.max(12, Math.min(e.clientX + 12, innerWidth - dymek.offsetWidth - 12)) + "px";
  dymek.style.top = Math.min(e.clientY + 22, innerHeight - dymek.offsetHeight - 12) + "px";
}

pole.addEventListener("click", (e) => {
  const z = getSelection().isCollapsed && podMyszka(e);
  if (!z) return;
  if (z.cicho) odznaczone = odznaczone.filter(([od]) => od !== z.od);
  else odznaczone.push([z.od, z.do]);
  rysuj();
  pokaz(e, podMyszka(e));
});
// Na telefonie stuknięcie w zwrot ma go odznaczyć, a nie wysunąć klawiaturę.
pole.addEventListener("mousedown", (e) => {
  if (matchMedia("(pointer: coarse)").matches && podMyszka(e)) e.preventDefault();
});
pole.addEventListener("mousemove", (e) => pokaz(e, e.buttons ? null : podMyszka(e)));
pole.addEventListener("mouseleave", (e) => pokaz(e, null));

// --- pole i przyciski ------------------------------------------------------

pole.addEventListener("input", (e) => {
  rysuj();
  pokaz(e, null);
});
pole.addEventListener("paste", (e) => {
  e.preventDefault();
  wstaw(zeSchowka(e.clipboardData), tekst === przyklad);
});
pole.addEventListener("copy", (e) => {
  const s = getSelection(), kopia = document.createElement("div");
  if (s.isCollapsed) return;
  kopia.append(s.getRangeAt(0).cloneContents());
  e.clipboardData.setData("text/plain", String(s));
  e.clipboardData.setData("text/html", oczysc(kopia.innerHTML));
  e.preventDefault();
});
pole.addEventListener("dragstart", (e) => e.preventDefault());
pole.addEventListener("drop", (e) => {
  e.preventDefault();
  wstaw(zeSchowka(e.dataTransfer), tekst === przyklad);
});

$("wroc").addEventListener("click", () => {
  odznaczone = [];
  rysuj();
});
$("czysc").addEventListener("click", () => wstaw(tekst.trim() ? "" : zMarkdowna(PRZYKLAD), true));

const SKALE = [0.7, 0.85, 1, 1.2, 1.45, 1.75, 2.1];
let skala = Number(localStorage.wodolejSkala ?? 2);
function litery(zmiana) {
  skala = Math.max(0, Math.min(SKALE.length - 1, skala + zmiana)) || 0;
  $("edytor").style.setProperty("--skala", SKALE[skala]);
  $("mniej").disabled = skala === 0;
  $("wiecej").disabled = skala === SKALE.length - 1;
  localStorage.wodolejSkala = skala;
  maluj();
}
$("mniej").addEventListener("click", () => litery(-1));
$("wiecej").addEventListener("click", () => litery(1));

document.execCommand("defaultParagraphSeparator", false, "p");
pole.innerHTML = zMarkdowna(PRZYKLAD);
rysuj();
przyklad = tekst;
litery(0);
new ResizeObserver(maluj).observe(pole);
document.fonts.ready.then(maluj);
