// tr_adres'in JavaScript karşılığı (tarayıcı ve Node). Python sürümüyle aynı sonucu verir.
// Kullanım: const t = TrAdres.kur(ham);  // ham: adres.json.gz'nin açılmış JSON'u
//           t.duzelt("Avcilar ist"); t.oner("kad", "İstanbul"); t.dogrula("Ankara", "Avcılar");
(function (kok) {
  "use strict";

  // ---------------------------------------------------------------- metin yardımcıları (_metin.py)
  const KATLA = { "ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u", "â": "a", "î": "i", "û": "u", "i": "i" };
  const DURAK = new Set(
    ("mah mh mahalle mahallesi mahallessi koy koyu ilce ilcesi il ili sehir " +
      "sk sok sokak sokagi cd cad cadde caddesi bulvar bulvari blv no kat daire apt apartman " +
      "turkiye tr tc").split(" "));
  const TAKMA_AD = { antep: 27, urfa: 63, maras: 46, icel: 33 };
  const SIRA = {};
  Array.from("abcçdefgğhıijklmnoöprsştuüvyz").forEach((h, i) => { SIRA[h] = i; });

  function kucuk(m) { return m.replace(/I/g, "ı").replace(/İ/g, "i").toLowerCase(); }
  function katla(m) {
    let s = "";
    for (const h of kucuk(m)) s += KATLA[h] || h;
    return s.replace(/[^0-9a-z]+/g, " ").trim();
  }
  function sozcukler(m) { const k = katla(m); return k ? k.split(" ") : []; }
  function siraAnahtari(m) {
    return Array.from(kucuk(m)).map((h) => (h in SIRA ? SIRA[h] : 100 + h.codePointAt(0)));
  }
  function karsilastir(a, b) {
    const n = Math.min(a.length, b.length);
    for (let i = 0; i < n; i++) if (a[i] !== b[i]) return a[i] < b[i] ? -1 : 1;
    return a.length === b.length ? 0 : a.length < b.length ? -1 : 1;
  }
  function sorguAnahtari(m) { return sozcukler(m).filter((t) => !DURAK.has(t)).join(" "); }

  // Optimal string alignment uzaklığı; sınır aşılırsa sinir + 1.
  function mesafe(a, b, sinir) {
    if (a === b) return 0;
    if (Math.abs(a.length - b.length) > sinir) return sinir + 1;
    let onceki2 = [];
    let onceki = Array.from({ length: b.length + 1 }, (_, i) => i);
    for (let i = 1; i <= a.length; i++) {
      const ca = a[i - 1];
      const simdiki = new Array(b.length + 1).fill(0);
      simdiki[0] = i;
      for (let j = 1; j <= b.length; j++) {
        const cb = b[j - 1];
        const maliyet = ca === cb ? 0 : 1;
        simdiki[j] = Math.min(onceki[j] + 1, simdiki[j - 1] + 1, onceki[j - 1] + maliyet);
        if (i > 1 && j > 1 && ca === b[j - 2] && a[i - 2] === cb) {
          simdiki[j] = Math.min(simdiki[j], onceki2[j - 2] + 1);
        }
      }
      if (Math.min(...simdiki) > sinir) return sinir + 1;
      onceki2 = onceki; onceki = simdiki;
    }
    return onceki[onceki.length - 1];
  }

  function puan(sorgu, aday, onekMin, icerir) {
    if (!sorgu || !aday) return 0;
    if (sorgu === aday) return 1;
    const oran = sorgu.length / aday.length;
    if (sorgu.length >= onekMin && aday.startsWith(sorgu)) return 0.80 + 0.15 * oran;
    if (sorgu.length >= onekMin && (" " + aday).includes(" " + sorgu) && aday.includes(" ")) return 0.70 + 0.10 * oran;
    if (aday.includes(" ") && sorgu === aday.replace(/ /g, "")) return 0.97;
    const n = sorgu.length;
    if (n >= 4) {
      const izin = n < 8 ? 1 : 2;
      const d = mesafe(sorgu, aday, izin);
      if (d <= izin) return 1.0 - 0.15 * d;
      if (aday.length > n) {
        const d2 = mesafe(sorgu, aday.slice(0, n), izin);
        if (d2 <= izin && n >= 5) return 0.70 - 0.05 * d2;
      }
    }
    if (icerir && n >= 3 && aday.includes(sorgu)) return 0.45;
    return 0;
  }

  // Python round(x, 3) gibi: yarım değerde çifte yuvarlar.
  function yuvarla3(x) {
    const k = x * 16;
    if (Number.isInteger(k) && k % 2 !== 0) {
      const alt = Math.floor(x * 1000);
      return (alt % 2 === 0 ? alt : alt + 1) / 1000;
    }
    return Number(x.toFixed(3));
  }

  // ---------------------------------------------------------------- veri (_veri.py)
  class AdresHatasi extends Error {}

  function mahalleKur(m) {
    const tam = katla(m[0]);
    const anahtarlar = [tam];
    for (const ek of [" koyu", " koy"]) if (tam.endsWith(ek)) anahtarlar.push(tam.slice(0, -ek.length));
    return { ad: m[0], koy: !!m[1], postaKodlari: m[2] ? m[2].split(",") : [], anahtarlar };
  }

  function kur(ham) {
    const iller = [], ilPlaka = new Map(), ilAnahtar = new Map(), tumIlceler = [];
    for (const [plaka, ad, ilceler] of ham.iller) {
      const il = { plaka, ad, anahtar: katla(ad), ilceler: [] };
      il.ilceler = ilceler.map((c) => ({ ad: c[0], anahtar: katla(c[0]), il, ham: c[1], liste: null }));
      iller.push(il); ilPlaka.set(plaka, il); ilAnahtar.set(il.anahtar, il);
      tumIlceler.push(...il.ilceler);
    }
    const mahalleler_ = (c) => {
      if (c.liste === null) { c.liste = c.ham.map(mahalleKur); c.ham = null; }
      return c.liste;
    };
    let postaIdx = null;
    const posta = () => {
      if (postaIdx === null) {
        postaIdx = new Map();
        for (const c of tumIlceler) {
          for (const m of mahalleler_(c)) {
            for (const kod of m.postaKodlari) {
              if (!postaIdx.has(kod)) postaIdx.set(kod, []);
              postaIdx.get(kod).push([c, m]);
            }
          }
        }
      }
      return postaIdx;
    };

    function ilBul(ad) {
      if (typeof ad === "number") return ilPlaka.get(ad) || null;
      if (typeof ad !== "string") return null;
      const k = sorguAnahtari(ad);
      if (/^[0-9]+$/.test(k)) return ilPlaka.get(parseInt(k, 10)) || null;
      let il = ilAnahtar.get(k) || null;
      if (il === null && Object.prototype.hasOwnProperty.call(TAKMA_AD, k)) il = ilPlaka.get(TAKMA_AD[k]);
      return il;
    }
    function ilceBul(il, ad) {
      const k = katla(ad);
      return il.ilceler.find((c) => c.anahtar === k) || null;
    }
    function mahalleBul(c, ad) {
      const tam = katla(ad), kisa = sorguAnahtari(ad);
      return mahalleler_(c).find((m) => m.anahtarlar.includes(tam) || (kisa && m.anahtarlar.includes(kisa))) || null;
    }

    // ------------------------------------------------------------ eşleştirici (_ara.py)
    const MAX_SOZCUK = 4, ESIK = 0.65, MAHALLE_ESIK = 0.75;

    function aralar(sozcuk, rakamliOlur) {
      const cikti = [];
      for (let i = 0; i < sozcuk.length; i++) {
        for (let j = i + 1; j <= Math.min(sozcuk.length, i + MAX_SOZCUK); j++) {
          const parca = sozcuk.slice(i, j);
          if (!rakamliOlur && parca.some((p) => /[0-9]/.test(p))) continue;
          cikti.push([i, j, parca.join(" ")]);
        }
      }
      return cikti;
    }
    const ayrik = (a, b) => a === null || b === null || a[1] <= b[0] || b[1] <= a[0];

    function enIyi(anahtarlar, ar_, onekMin, icerir, yasak) {
      let en = 0, enAralik = null;
      for (const ar of ar_) {
        if (yasak && yasak.length && !yasak.every((y) => ayrik(ar, y))) continue;
        for (const k of anahtarlar) {
          const p = puan(ar[2], k, onekMin, icerir);
          if (p > en || (p === en && p > 0 && enAralik !== null && (ar[1] - ar[0]) > (enAralik[1] - enAralik[0]))) {
            en = p; enAralik = ar;
          }
        }
      }
      return [en, enAralik];
    }

    function mahalleSirala(c, ar_, yasak, onekMin, icerir, postaKodu) {
      const sonuc = [];
      for (const m of mahalleler_(c)) {
        let [p] = enIyi(m.anahtarlar, ar_, onekMin, icerir, yasak);
        if (postaKodu && p > 0 && m.postaKodlari.includes(postaKodu)) p = Math.min(1.0, p + 0.1);
        if (p > 0) sonuc.push([p, m, siraAnahtari(m.ad)]);
      }
      sonuc.sort((a, b) => (b[0] - a[0]) || karsilastir(a[2], b[2]));
      return sonuc;
    }

    function adaylar_(metin, o) {
      const il = o.il || null, ilce = o.ilce || null;
      const onekMin = o.onekMin === undefined ? 3 : o.onekMin;
      const otomatik = !!o.otomatik, n = o.n === undefined ? 5 : o.n;
      const sozcuk = sozcukler(metin).filter((t) => !DURAK.has(t));
      if (!sozcuk.length) return [];
      const icerir = otomatik;
      const pk = sozcuk.find((t) => t.length === 5 && /^[0-9]+$/.test(t) && posta().has(t)) || null;

      if (pk && sozcuk.length === 1 && ilce === null && il === null) {
        const yerler = posta().get(pk);
        const ilceler = new Map();
        for (const [c] of yerler) ilceler.set(c, c);
        if (ilceler.size === 1) {
          const c = ilceler.values().next().value;
          const ms = yerler.map((y) => y[1]);
          return [{ il: c.il, ilce: c, mahalle: ms.length === 1 ? ms[0] : null, puan: 0.9 }];
        }
        return Array.from(ilceler.values())
          .sort((a, b) => (a.il.plaka - b.il.plaka) || karsilastir(siraAnahtari(a.ad), siraAnahtari(b.ad)))
          .map((c) => ({ il: c.il, ilce: c, mahalle: null, puan: 0.7 })).slice(0, n);
      }

      if (ilce !== null) {
        const sirali = mahalleSirala(ilce, aralar(sozcuk, true), [], onekMin, icerir, pk);
        return sirali.slice(0, n).map(([p, m]) => ({ il: ilce.il, ilce, mahalle: m, puan: p }));
      }

      const ilAralar = aralar(sozcuk, false);
      const tumAralar = aralar(sozcuk, true);

      const ilPuan = new Map();
      for (const x of (il !== null ? [il] : iller)) {
        let [p, ar] = enIyi([x.anahtar], ilAralar, onekMin, icerir);
        for (const [takma, pl] of Object.entries(TAKMA_AD)) {
          if (pl === x.plaka) {
            const [p2, ar2] = enIyi([takma], ilAralar.filter((a) => a[2].length >= 3), onekMin, icerir);
            if (p2 > p) { p = p2; ar = ar2; }
          }
        }
        if (p > 0) ilPuan.set(x.plaka, [p, ar]);
      }

      const kapsam = il !== null ? il.ilceler : tumIlceler;
      const ilcePuan = [];
      for (const c of kapsam) {
        const [p, ar] = enIyi([c.anahtar], ilAralar, onekMin, icerir);
        if (p > 0) ilcePuan.push([p, ar, c]);
      }
      const belirgin = [];
      for (const [plaka, [p, ar]] of ilPuan) if (p >= 0.8) belirgin.push([plaka, ar]);

      const cikti = [];
      const ilceAraligi = new Map();
      for (const [pC, arC, c] of ilcePuan) {
        if (pC < (!otomatik ? ESIK : 0.4)) continue;
        const [pI, arI] = ilPuan.get(c.il.plaka) || [0, null];
        let skor;
        if (il !== null) skor = pI === 0 ? pC : (pC + pI) / 2;
        else if (pI > 0 && ayrik(arC, arI)) skor = (pC + pI) / 2;
        else {
          skor = pC * 0.8;
          if (belirgin.some(([plaka, ar]) => plaka !== c.il.plaka && ayrik(arC, ar))) skor *= 0.5;
        }
        cikti.push({ il: c.il, ilce: c, mahalle: null, puan: skor });
        ilceAraligi.set(c.il.plaka + "|" + c.ad, arC);
      }

      for (const [plaka, [pI, arI]] of ilPuan) {
        if (pI < (!otomatik ? ESIK : 0.4)) continue;
        const engel = ilcePuan.some(([pC, arC]) => pC >= ESIK && ayrik(arC, arI));
        if (otomatik || !engel) cikti.push({ il: ilPlaka.get(plaka), ilce: null, mahalle: null, puan: pI * 0.85 });
      }

      if (pk) {
        const kodlu = new Set(posta().get(pk).map(([c]) => c.il.plaka + "|" + c.ad));
        for (const a of cikti) {
          if (a.ilce !== null && kodlu.has(a.il.plaka + "|" + a.ilce.ad)) a.puan = Math.min(1.0, a.puan + 0.15);
        }
      }

      const sirala = () => {
        const anahtar = (a) => [a.ilce ? siraAnahtari(a.ilce.ad) : [], siraAnahtari(a.il.ad)];
        cikti.forEach((a) => { a.k = anahtar(a); });
        cikti.sort((a, b) => (b.puan - a.puan) || ((a.ilce === null) - (b.ilce === null)) ||
          karsilastir(a.k[0], b.k[0]) || karsilastir(a.k[1], b.k[1]));
      };
      sirala();
      cikti.length = Math.min(cikti.length, n);

      for (const a of cikti) {
        if (a.ilce === null) continue;
        const yasak = [ilceAraligi.get(a.il.plaka + "|" + a.ilce.ad), (ilPuan.get(a.il.plaka) || [0, null])[1]]
          .filter((x) => x);
        const sirali = mahalleSirala(a.ilce, tumAralar, yasak, 3, false, pk);
        if (sirali.length && sirali[0][0] >= MAHALLE_ESIK && (sirali.length === 1 || sirali[0][0] - sirali[1][0] >= 0.02)) {
          a.mahalle = sirali[0][1];
          a.puan = (a.puan * 2 + sirali[0][0]) / 3;
        }
      }
      sirala();
      return cikti;
    }

    // ------------------------------------------------------------ genel API (__init__.py)
    const MIN_PUAN = 0.6, MIN_FARK = 0.05;

    function adres(a) {
      const m = a.mahalle;
      return {
        il: a.il.ad, plaka: a.il.plaka, ilce: a.ilce ? a.ilce.ad : null,
        mahalle: m ? m.ad : null, koy: !!(m && m.koy),
        postaKodlari: m ? m.postaKodlari.slice() : [], puan: yuvarla3(a.puan),
        // Python'daki str(adres)
        metin: [m ? (m.koy ? m.ad : m.ad + " Mah.") : null, a.ilce ? a.ilce.ad : null, a.il.ad].filter(Boolean).join(", "),
      };
    }
    function _il(ad) {
      const il = ilBul(ad);
      if (il === null) throw new AdresHatasi("Bilinmeyen il: " + JSON.stringify(ad));
      return il;
    }
    function _ilce(il, ilce) {
      const i = _il(il), c = ilceBul(i, ilce);
      if (c === null) throw new AdresHatasi(i.ad + " ilinde " + JSON.stringify(ilce) + " adlı ilçe yok");
      return c;
    }
    const sirali = (liste) => liste.map((x) => [siraAnahtari(x), x]).sort((a, b) => karsilastir(a[0], b[0])).map((x) => x[1]);
    const benzersiz = (liste) => Array.from(new Set(liste));
    // Python sorted(str) kod noktası sırası; JS varsayılan sıralama UTF-16 sırası. Posta kodları ASCII rakamdır.
    const kodSirala = (liste) => liste.slice().sort();

    function oner(metin, il, ilce, n) {
      let i = null, c = null;
      if (il !== undefined && il !== null) { i = ilBul(il); if (i === null) return []; }
      if (ilce !== undefined && ilce !== null) {
        if (i === null) return [];
        c = ilceBul(i, ilce); if (c === null) return [];
      }
      return adaylar_(metin, { il: i, ilce: c, onekMin: 1, otomatik: true, n: n === undefined ? 8 : n }).map(adres);
    }
    const oneriEki = (o) => (o.length ? " (şunu mu demek istediniz: " + (o[0].mahalle || o[0].ilce || o[0].il) + "?)" : "");

    function dogrula(il, ilce, mahalle, postaKodu) {
      const hatalar = [];
      let i = null, c = null;
      if (il) {
        i = ilBul(il);
        if (i === null) hatalar.push("'" + il + "' adlı bir il yok" + oneriEki(oner(il, null, null, 1)));
      }
      if (ilce) {
        if (i !== null) {
          c = ilceBul(i, ilce);
          if (c === null) {
            const baska = tumIlceler.filter((x) => x.anahtar === katla(ilce)).map((x) => x.il.ad);
            if (baska.length) hatalar.push("'" + ilce + "' ilçesi " + i.ad + " ilinde değil; " + baska.join(", ") + " ilinde");
            else hatalar.push("'" + ilce + "' adlı bir ilçe " + i.ad + " ilinde yok" + oneriEki(oner(ilce, i.ad, null, 1)));
          }
        } else if (!il) {
          const adaylar = tumIlceler.filter((x) => x.anahtar === katla(ilce));
          if (!adaylar.length) hatalar.push("'" + ilce + "' adlı bir ilçe yok" + oneriEki(oner(ilce, null, null, 1)));
          else if (adaylar.length === 1) c = adaylar[0];
        }
      }
      if (mahalle) {
        if (c !== null) {
          if (mahalleBul(c, mahalle) === null) {
            hatalar.push("'" + mahalle + "' adlı mahalle/köy " + c.ad + " (" + c.il.ad + ") içinde yok" +
              oneriEki(oner(mahalle, c.il.ad, c.ad, 1)));
          }
        } else if (i === null && !ilce) hatalar.push("mahalle doğrulamak için ilçe de gerekir");
      }
      if (postaKodu) {
        const kod = String(postaKodu).trim();
        const yerler = posta().get(kod);
        if (!yerler || !yerler.length) hatalar.push("'" + kod + "' PTT listesinde yok");
        else if (c !== null) {
          const kodlu = yerler.filter(([ch]) => ch === c).map(([, m]) => m);
          if (!kodlu.length) hatalar.push(kod + " posta kodu " + c.ad + " (" + c.il.ad + ") ilçesine ait değil");
          else if (mahalle && mahalleBul(c, mahalle) !== null && !kodlu.includes(mahalleBul(c, mahalle))) {
            hatalar.push(kod + " posta kodu '" + mahalle + "' mahallesine ait değil");
          }
        } else if (i !== null && !yerler.some(([ch]) => ch.il === i)) {
          hatalar.push(kod + " posta kodu " + i.ad + " iline ait değil");
        }
      }
      return hatalar;
    }

    return {
      AdresHatasi,
      iller: () => iller.map((i) => i.ad),
      plaka: (il) => { const i = ilBul(il); return i ? i.plaka : null; },
      ilAdi: (kod) => { const i = ilPlaka.get(kod); return i ? i.ad : null; },
      ilceler: (il) => sirali(_il(il).ilceler.map((c) => c.ad)),
      mahalleler: (il, ilce) => sirali(mahalleler_(_ilce(il, ilce)).map((m) => m.ad)),
      postaKodu: (il, ilce, mahalle) => {
        const c = _ilce(il, ilce);
        if (mahalle !== undefined && mahalle !== null) {
          const m = mahalleBul(c, mahalle);
          if (m === null) throw new AdresHatasi(c.il.ad + ", " + c.ad + " içinde " + JSON.stringify(mahalle) + " adlı mahalle/köy yok");
          return kodSirala(m.postaKodlari);
        }
        return kodSirala(benzersiz(mahalleler_(c).flatMap((m) => m.postaKodlari)));
      },
      postaKoduAra: (kod) => {
        let s = String(kod).trim();
        if (/^[0-9]+$/.test(s)) s = s.padStart(5, "0");
        return (posta().get(s) || []).slice().sort((a, b) =>
          (a[0].il.plaka - b[0].il.plaka) || karsilastir(siraAnahtari(a[0].ad), siraAnahtari(b[0].ad)) ||
          karsilastir(siraAnahtari(a[1].ad), siraAnahtari(b[1].ad))).map(([c, m]) => ({
          il: c.il.ad, plaka: c.il.plaka, ilce: c.ad, mahalle: m.ad, koy: m.koy,
          postaKodlari: m.postaKodlari.slice(), puan: 1,
          metin: (m.koy ? m.ad : m.ad + " Mah.") + ", " + c.ad + ", " + c.il.ad,
        }));
      },
      dogrula,
      gecerli: (il, ilce, mahalle, postaKodu) => {
        if (!(il || ilce || mahalle || postaKodu)) return false;
        return dogrula(il, ilce, mahalle, postaKodu).length === 0;
      },
      adaylar: (metin, n) => adaylar_(metin, { n: n === undefined ? 5 : n }).map(adres),
      duzelt: (metin) => {
        const liste = adaylar_(metin, { n: 3 });
        if (!liste.length) return null;
        const ilk = liste[0];
        if (ilk.puan < MIN_PUAN) return null;
        if (liste.length > 1 && ilk.puan - liste[1].puan < MIN_FARK) return null;
        return adres(ilk);
      },
      oner,
      veriBilgisi: () => ({
        kaynak: ham.kaynak, tarih: ham.tarih, araci: ham.araci || "", il: iller.length, ilce: tumIlceler.length,
        mahalle: ham.iller.reduce((t, il) => t + il[2].reduce((s, c) => s + (c[1] ? c[1].length : mahalleler_(c).length), 0), 0),
      }),
    };
  }

  // Tarayıcıda: gzip'li veriyi indirip açar. Node'da zlib kullanın.
  async function yukle(url) {
    const yanit = await fetch(url);
    if (!yanit.ok) throw new Error("Veri indirilemedi: HTTP " + yanit.status);
    const akis = yanit.body.pipeThrough(new DecompressionStream("gzip"));
    return kur(JSON.parse(await new Response(akis).text()));
  }

  const api = { kur, yukle, katla, AdresHatasi };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else kok.TrAdres = api;
})(this);
