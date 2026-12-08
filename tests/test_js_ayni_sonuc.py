"""docs/tr-adres.js (web demosu) Python sürümüyle aynı sonucu vermeli."""
import json
import random
import shutil
import subprocess
from pathlib import Path

import pytest

import tr_adres as ta
from tr_adres._metin import katla
from tr_adres._veri import yukle

KOK = Path(__file__).resolve().parent.parent
JS = KOK / "docs" / "tr-adres.js"
KOPRU = """
const zlib = require("zlib"), fs = require("fs");
const T = require(process.argv[1]);
const t = T.kur(JSON.parse(zlib.gunzipSync(fs.readFileSync(process.argv[2]))));
const g = JSON.parse(fs.readFileSync(0, "utf8"));
const a = (x) => x && [x.il, x.plaka, x.ilce, x.mahalle, x.koy, x.postaKodlari, x.puan, x.metin];
const hata = (f) => { try { return f(); } catch (e) { return { hata: e.constructor.name }; } };
const sonuc = {
  duzelt: g.metinler.map((m) => a(t.duzelt(m))),
  adaylar: g.metinler.map((m) => t.adaylar(m, 5).map(a)),
  oner: g.oner.map(([m, il, ilce]) => t.oner(m, il, ilce).map(a)),
  dogrula: g.dogrula.map((x) => t.dogrula(...x)),
  gecerli: g.dogrula.map((x) => t.gecerli(...x)),
  listeler: g.listeler.map(([il, ilce]) => hata(() => ilce === null ? t.ilceler(il) : t.mahalleler(il, ilce))),
  postaKodu: g.postaKodu.map(([il, ilce, m]) => hata(() => t.postaKodu(il, ilce, m))),
  postaAra: g.posta.map((k) => t.postaKoduAra(k).map(a)),
  plaka: g.iller.map((i) => t.plaka(i)),
  ilAdi: [-1, 0, 1, 34, 81, 82].map((k) => t.ilAdi(k)),
  iller: t.iller(),
  bilgi: t.veriBilgisi(),
};
process.stdout.write(JSON.stringify(sonuc));
"""


def _a(x):
    return x and [x.il, x.plaka, x.ilce, x.mahalle, x.koy, list(x.posta_kodlari), x.puan, str(x)]


def _hata(f):
    try:
        return f()
    except ta.AdresHatasi:
        return {"hata": "AdresHatasi"}


def _bozuk(r, s):
    """Yazım hatası: harf sil, değiştir, ekle ya da yer değiştir."""
    if len(s) < 3:
        return s
    i = r.randrange(len(s) - 1)
    islem = r.choice("sdey")
    if islem == "s":
        return s[:i] + s[i + 1:]
    if islem == "d":
        return s[:i] + r.choice("abcdefghijklmnoprstuvyz") + s[i + 1:]
    if islem == "e":
        return s[:i] + r.choice("aeiıou") + s[i:]
    return s[:i] + s[i + 1] + s[i] + s[i + 2:]


def _girdiler():
    r = random.Random(1337)
    v = yukle()
    ilceler_ = v.tum_ilceler
    metinler, oner_, dogrula_ = [], [], []
    ornekler = ["Avcilar ist", "KADIKOY/ISTANBUL", "ist avcilar ambarli mah", "merkez", "Avcılar Ankara", "antep",
                "urfa merkez", "istnbul", "ankra cankaya", "34315", "06100", "34", "istanbul", "", "   ", "mah sok no",
                "mustafakemalpasa", "mustafa kemal pasa bursa", "Gölbaşı", "kar", "sultanbeyli 34920", "izmir 35000",
                "Çankırı", "CANKIRI", "avc", "Şişli İstanbul Mecidiyeköy"]
    metinler += ornekler
    for _ in range(260):
        c = r.choice(ilceler_)
        ms = c.mahalleler
        m = r.choice(ms) if ms and r.random() < 0.6 else None
        il_adi = c.il.ad
        parcalar = [c.ad]
        if r.random() < 0.7:
            parcalar.append(il_adi if r.random() < 0.6 else il_adi[: r.randint(2, max(2, len(il_adi)))])
        if m is not None:
            parcalar.append(m.ad.replace(" Mah.", ""))
            if r.random() < 0.3:
                parcalar.append("mah")
            if r.random() < 0.3 and m.posta_kodlari:
                parcalar.append(m.posta_kodlari[0])
        r.shuffle(parcalar) if r.random() < 0.3 else None
        s = r.choice([" ", " ", "/", ", ", "-"]).join(parcalar)
        k = r.random()
        if k < 0.25:
            s = katla(s)
        elif k < 0.4:
            s = s.upper()
        elif k < 0.7:
            s = _bozuk(r, s)
        metinler.append(s)
    for _ in range(60):
        metinler.append("".join(r.choice("abcçdefgğhıijklmnoöprsştuüvyz 0123456789") for _ in range(r.randint(1, 14))))
    for _ in range(40):
        c = r.choice(ilceler_)
        if c.mahalleler and c.mahalleler[0].posta_kodlari:
            metinler.append(r.choice(c.mahalleler).posta_kodlari[0])
    # otomatik tamamlama: farklı kapsamlar
    for _ in range(120):
        c = r.choice(ilceler_)
        girdi = c.ad[: r.randint(1, max(1, len(c.ad)))]
        kapsam = r.choice(["yok", "il", "ilce"])
        if kapsam == "yok":
            oner_.append([girdi, None, None])
        elif kapsam == "il":
            oner_.append([girdi, c.il.ad if r.random() < 0.5 else c.il.plaka, None])
        else:
            mm = r.choice(c.mahalleler).ad if c.mahalleler else "a"
            oner_.append([mm[: r.randint(1, len(mm))], c.il.ad, c.ad])
    oner_ += [["a", "Yokil", None], ["a", "İstanbul", "Yokilce"], ["", None, None], ["avc", None, None],
              ["gum", "İstanbul", "Avcılar"], ["kad", "istanbul", None]]
    # doğrulama
    for _ in range(150):
        c = r.choice(ilceler_)
        m = r.choice(c.mahalleler) if c.mahalleler else None
        il = c.il.ad if r.random() < 0.7 else r.choice(v.iller).ad
        ilce = c.ad if r.random() < 0.8 else _bozuk(r, c.ad)
        mah = (m.ad if m else None) if r.random() < 0.7 else None
        if mah and r.random() < 0.2:
            mah = _bozuk(r, mah)
        kod = (m.posta_kodlari[0] if m and m.posta_kodlari else None) if r.random() < 0.6 else r.choice([None, "00000", "34315", "06100"])
        dogrula_.append([il if r.random() < 0.9 else None, ilce if r.random() < 0.9 else None, mah, kod])
    dogrula_ += [[None, None, None, None], ["İstanbul", "Avcılar", "Ambarlı", "34315"], ["Ankara", "Avcılar", None, None],
                 [None, "Avcılar", None, None], [None, "Merkez", None, None], [None, None, "Ambarlı", None],
                 [None, None, None, "34315"], ["Avcilarr", None, None, None], ["istanbul", "avcilarr", None, None]]
    listeler = [[i.ad, None] for i in r.sample(v.iller, 5)] + [["Yok", None], [34, None], ["34", "Avcılar"],
                                                                     ["İstanbul", "Yok"]]
    for c in r.sample(ilceler_, 8):
        listeler.append([c.il.ad, c.ad])
    posta_kodu_ = [[c.il.ad, c.ad, None] for c in r.sample(ilceler_, 8)] + [["Yok", "x", None], ["İstanbul", "Avcılar", "Yok"],
                                                                           ["İstanbul", "Avcılar", "Ambarlı"]]
    posta = ["34315", "6100", "06100", " 34315 ", "00000", "abc", "", "34920"]
    posta += [r.choice(ilceler_).mahalleler[0].posta_kodlari[0] for _ in range(10) if True]
    iller_ = ["İstanbul", "istanbul", "34", 34, "antep", "Urfa", "maras", "icel", "yok", "", 81, 82, 0, "34 mah"]
    return {"metinler": metinler, "oner": oner_, "dogrula": dogrula_, "listeler": listeler,
            "postaKodu": posta_kodu_, "posta": posta, "iller": iller_}


@pytest.mark.skipif(shutil.which("node") is None, reason="node kurulu değil")
def test_js_python_ile_ayni():
    g = _girdiler()
    cikti = subprocess.run(
        ["node", "-e", KOPRU, str(JS), str(KOK / "docs" / "adres.json.gz")], input=json.dumps(g),
        capture_output=True, text=True, encoding="utf-8", check=True).stdout
    js = json.loads(cikti)
    for i, m in enumerate(g["metinler"]):
        assert _a(ta.duzelt(m)) == js["duzelt"][i], ("duzelt", m)
        assert [_a(x) for x in ta.adaylar(m)] == js["adaylar"][i], ("adaylar", m)
    for (m, il, ilce), j in zip(g["oner"], js["oner"]):
        assert [_a(x) for x in ta.oner(m, il=il, ilce=ilce)] == j, ("oner", m, il, ilce)
    for x, j, gec in zip(g["dogrula"], js["dogrula"], js["gecerli"]):
        assert ta.dogrula(*x) == j, ("dogrula", x)
        assert ta.gecerli(*x) == gec, ("gecerli", x)
    for (il, ilce), j in zip(g["listeler"], js["listeler"]):
        assert _hata(lambda: ta.ilceler(il) if ilce is None else ta.mahalleler(il, ilce)) == j, ("liste", il, ilce)
    for (il, ilce, m), j in zip(g["postaKodu"], js["postaKodu"]):
        assert _hata(lambda: ta.posta_kodu(il, ilce, m)) == j, ("posta_kodu", il, ilce, m)
    for k, j in zip(g["posta"], js["postaAra"]):
        assert [_a(x) for x in ta.posta_kodu_ara(k)] == j, ("posta_kodu_ara", k)
    assert [ta.plaka(i) for i in g["iller"]] == js["plaka"]
    assert [ta.il_adi(k) for k in [-1, 0, 1, 34, 81, 82]] == js["ilAdi"]
    assert ta.iller() == js["iller"]
    b = ta.veri_bilgisi()
    assert [b["kaynak"], b["tarih"], b["araci"], b["il"], b["ilce"], b["mahalle"]] == \
        [js["bilgi"][k] for k in ("kaynak", "tarih", "araci", "il", "ilce", "mahalle")]
    # girdilerin gerçekten çeşitli olduğunu doğrula (hepsi None çıkmasın)
    cozulen = sum(1 for x in js["duzelt"] if x is not None)
    assert cozulen > 100, cozulen
    assert sum(1 for x in js["dogrula"] if x) > 30 and sum(1 for x in js["dogrula"] if not x) > 10


def test_web_verisi_paketteki_veriyle_ayni():
    assert (KOK / "docs" / "adres.json.gz").read_bytes() == (KOK / "tr_adres" / "veri" / "adres.json.gz").read_bytes()
