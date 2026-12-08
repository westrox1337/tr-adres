import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout


from tr_adres import (AdresHatasi, adaylar, dogrula, duzelt, gecerli, il_adi, ilceler, iller, mahalleler, oner, plaka,
                      posta_kodu, posta_kodu_ara, veri_bilgisi)
from tr_adres.__main__ import main
from tr_adres._metin import katla, kucuk, buyuk, mesafe, puan


def cli(*argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        kod = main(list(argv))
    return kod, out.getvalue(), err.getvalue()


class DocTest(unittest.TestCase):
    def test_docstring_ornekleri(self):
        import doctest
        import tr_adres
        self.assertEqual(doctest.testmod(tr_adres).failed, 0)


class MetinTest(unittest.TestCase):
    def test_turkce_harf(self):
        self.assertEqual(kucuk("IŞIK İZMİR"), "ışık izmir")
        self.assertEqual(buyuk("ışık izmir"), "IŞIK İZMİR")

    def test_katla(self):
        for s in ("Çankırı", "ÇANKIRI", "cankiri", "çankırı", "CANKIRI"):
            self.assertEqual(katla(s), "cankiri")
        self.assertEqual(katla("Mustafa Kemal-Paşa"), "mustafa kemal pasa")

    def test_mesafe(self):
        self.assertEqual(mesafe("avcilar", "avcilar", 2), 0)
        self.assertEqual(mesafe("avcilar", "avcilr", 2), 1)
        self.assertEqual(mesafe("istnabul", "istanbul", 2), 1)  # yer değiştirme tek hata
        self.assertGreater(mesafe("ankara", "izmir", 2), 2)

    def test_puan_sirasi(self):
        self.assertEqual(puan("istanbul", "istanbul"), 1.0)
        self.assertGreater(puan("istanbul", "istanbul"), puan("ist", "istanbul"))
        self.assertGreater(puan("ist", "istanbul"), puan("istnabul", "istanbul"))
        self.assertEqual(puan("xyz", "istanbul"), 0.0)
        self.assertEqual(puan("is", "istanbul"), 0.0)  # çok kısa önek yok sayılır
        self.assertGreater(puan("is", "istanbul", onek_min=1), 0)


class VeriTest(unittest.TestCase):
    """Paketlenen verinin kendi içinde tutarlı ve bilinen gerçeklerle uyumlu olduğunu doğrular."""

    def test_sayilar(self):
        b = veri_bilgisi()
        self.assertEqual(b["il"], 81)
        self.assertEqual(b["ilce"], 973)
        self.assertGreater(b["mahalle"], 70000)
        self.assertIn("PTT", b["kaynak"])

    def test_plakalar(self):
        self.assertEqual(len(iller()), 81)
        self.assertEqual([plaka(i) for i in iller()], list(range(1, 82)))
        self.assertEqual(il_adi(34), "İstanbul")
        self.assertEqual(il_adi(6), "Ankara")
        self.assertEqual(il_adi(35), "İzmir")
        self.assertEqual(il_adi(81), "Düzce")
        self.assertIsNone(il_adi(82))
        self.assertEqual(plaka("istanbul"), 34)
        self.assertIsNone(plaka("Atlantis"))

    def test_bilinen_ilce_sayilari(self):
        self.assertEqual(len(ilceler("İstanbul")), 39)
        self.assertEqual(len(ilceler("Ankara")), 25)
        self.assertEqual(len(ilceler("İzmir")), 30)
        self.assertEqual(len(ilceler("Bayburt")), 3)

    def test_ilce_il_iliskisi(self):
        self.assertIn("Avcılar", ilceler("İstanbul"))
        self.assertIn("Çankaya", ilceler("Ankara"))
        self.assertIn("Konak", ilceler("İzmir"))
        self.assertNotIn("Avcılar", ilceler("Ankara"))

    def test_mahalle_ve_posta(self):
        mah = mahalleler("İstanbul", "Avcılar")
        self.assertEqual(len(mah), 10)
        self.assertIn("Ambarlı", mah)
        self.assertEqual(posta_kodu("İstanbul", "Avcılar", "Ambarlı"), ["34315"])
        self.assertIn("34310", posta_kodu("İstanbul", "Avcılar"))

    def test_her_mahallenin_bes_haneli_kodu_var(self):
        for il in iller():
            for ilce in ilceler(il):
                kodlar = posta_kodu(il, ilce)
                self.assertTrue(kodlar, (il, ilce))
                for k in kodlar:
                    self.assertRegex(k, r"^\d{5}$", (il, ilce))
                    # posta kodunun ilk iki hanesi çoğunlukla plakadır; en azından 01-81 aralığında olmalı
                    self.assertTrue(1 <= int(k[:2]) <= 81, (il, ilce, k))

    def test_koy_ayrimi(self):
        koyler = [m for m in mahalleler("Adıyaman", "Merkez") if m.endswith("Köyü")]
        self.assertIn("Ağcin Köyü", koyler)
        self.assertIn("Ambarlı", mahalleler("İstanbul", "Avcılar"))  # mahalleye "Köyü" eklenmez

    def test_posta_kodu_ters_sorgu(self):
        sonuc = posta_kodu_ara("34315")
        self.assertTrue(sonuc)
        self.assertTrue(all(a.ilce == "Avcılar" and a.il == "İstanbul" for a in sonuc))
        self.assertIn("Ambarlı", {a.mahalle for a in sonuc})
        self.assertEqual(posta_kodu_ara(34315), sonuc)
        self.assertEqual(posta_kodu_ara("00000"), [])

    def test_bilinmeyen_il_hata(self):
        with self.assertRaises(AdresHatasi):
            ilceler("Atlantis")
        with self.assertRaises(AdresHatasi):
            mahalleler("İstanbul", "Atlantis")
        with self.assertRaises(AdresHatasi):
            posta_kodu("İstanbul", "Avcılar", "Yok Mahallesi")

    def test_il_plakayla_ve_takma_adla(self):
        self.assertEqual(ilceler(34), ilceler("İstanbul"))
        self.assertEqual(ilceler("34"), ilceler("İstanbul"))
        self.assertEqual(ilceler("Antep"), ilceler("Gaziantep"))
        self.assertEqual(ilceler("Urfa"), ilceler("Şanlıurfa"))


class DogrulamaTest(unittest.TestCase):
    def test_gecerli(self):
        self.assertTrue(gecerli("İstanbul", "Avcılar"))
        self.assertTrue(gecerli("istanbul", "avcilar"))  # harf farkı sorun değil
        self.assertTrue(gecerli("ISTANBUL", "AVCILAR", "AMBARLI MAH."))
        self.assertTrue(gecerli("İstanbul"))
        self.assertTrue(gecerli("İstanbul", "Avcılar", "Ambarlı", "34315"))

    def test_gecersiz(self):
        self.assertFalse(gecerli("Ankara", "Avcılar"))
        self.assertFalse(gecerli("İstanbul", "Avcilarr"))  # yazım hatası düzeltilmez
        self.assertFalse(gecerli("Atlantis"))
        self.assertFalse(gecerli("İstanbul", "Avcılar", "Yok"))
        self.assertFalse(gecerli("İstanbul", "Avcılar", "Ambarlı", "06100"))
        self.assertFalse(gecerli("İstanbul", "Avcılar", posta_kodu="99999"))
        self.assertFalse(gecerli())

    def test_mesajlar(self):
        (h,) = dogrula("Ankara", "Avcılar")
        self.assertIn("İstanbul", h)
        (h,) = dogrula("İstanbul", "Kadıkoy1")
        self.assertIn("ilçe", h)
        (h,) = dogrula("Istanbull")
        self.assertIn("İstanbul", h)  # öneri

    def test_ilsiz_ilce(self):
        self.assertEqual(dogrula(ilce="Avcılar"), [])  # tek ilde var
        self.assertEqual(dogrula(ilce="Merkez"), [])  # birden çok ilde var, il yok: çelişki yok
        self.assertTrue(dogrula(ilce="Yokilce"))

    def test_posta_ile_il_tutarliligi(self):
        self.assertEqual(dogrula(il="İstanbul", posta_kodu="34315"), [])
        self.assertTrue(dogrula(il="Ankara", posta_kodu="34315"))


class DuzeltTest(unittest.TestCase):
    def ad(self, metin):
        r = duzelt(metin)
        return str(r) if r else None

    def test_ornek(self):
        self.assertEqual(self.ad("Avcilar ist"), "Avcılar, İstanbul")

    def test_harf_ve_ayirac(self):
        self.assertEqual(self.ad("KADIKOY/ISTANBUL"), "Kadıköy, İstanbul")
        self.assertEqual(self.ad("besiktas, istanbul"), "Beşiktaş, İstanbul")
        self.assertEqual(self.ad("ist avcilar"), "Avcılar, İstanbul")
        self.assertEqual(self.ad("  ANKARA   çankaya "), "Çankaya, Ankara")

    def test_yazim_hatasi(self):
        self.assertEqual(self.ad("Avcilarr istanbul"), "Avcılar, İstanbul")
        self.assertEqual(self.ad("esenyurt istnabul"), "Esenyurt, İstanbul")
        self.assertEqual(self.ad("bagcilarr ist"), "Bağcılar, İstanbul")

    def test_il_tamamlanir(self):
        self.assertEqual(self.ad("avcilar"), "Avcılar, İstanbul")
        r = duzelt("Çankaya")
        self.assertEqual((r.il, r.plaka, r.ilce), ("Ankara", 6, "Çankaya"))

    def test_sadece_il(self):
        r = duzelt("istanbul")
        self.assertEqual((r.il, r.ilce, r.mahalle), ("İstanbul", None, None))
        self.assertEqual(str(duzelt("ist")), "İstanbul")
        self.assertEqual(str(duzelt("urfa")), "Şanlıurfa")
        self.assertEqual(str(duzelt("antep sahinbey")), "Şahinbey, Gaziantep")

    def test_mahalle(self):
        r = duzelt("istanbul avcılar ambarli mah")
        self.assertEqual((r.il, r.ilce, r.mahalle, r.posta_kodu), ("İstanbul", "Avcılar", "Ambarlı", "34315"))
        self.assertEqual(str(r), "Ambarlı Mah., Avcılar, İstanbul")

    def test_tum_ilceler_gidis_donus(self):
        """Her ilçe, resmi adıyla da ASCII-büyük harf yazımıyla da kendi iline geri çözülür (her 3. ilçe)."""
        tum = [(il, ilce) for il in iller() for ilce in ilceler(il)]
        self.assertEqual(len(tum), 973)
        for il, ilce in tum[::3]:
            for metin in (f"{ilce} {il}", f"{katla(ilce).upper()}/{katla(il).upper()}"):
                r = duzelt(metin)
                self.assertIsNotNone(r, metin)
                self.assertEqual((r.il, r.ilce), (il, ilce), metin)

    def test_adres_satirindan_ayiklar(self):
        self.assertEqual(self.ad("Atatürk Cad. No:5 Kadıköy İstanbul"), "Kadıköy, İstanbul")

    def test_koy(self):
        for metin in ("adiyaman merkez agcin", "Adıyaman Merkez Ağcin Köyü"):
            r = duzelt(metin)
            self.assertEqual((r.il, r.ilce, r.mahalle, r.koy), ("Adıyaman", "Merkez", "Ağcin Köyü", True))
            self.assertEqual(str(r), "Ağcin Köyü, Merkez, Adıyaman")

    def test_belirsiz_none(self):
        self.assertIsNone(duzelt("merkez"))  # 51 ilde var
        self.assertIsNone(duzelt("kar"))  # Karabük, Karaman, Kars
        self.assertIsNone(duzelt("gölbaşı"))  # Ankara ve Adıyaman
        self.assertEqual(self.ad("gölbaşı ankara"), "Gölbaşı, Ankara")
        self.assertEqual(self.ad("bolu merkez"), "Merkez, Bolu")

    def test_celiski_ve_anlamsiz(self):
        self.assertIsNone(duzelt("Avcılar Ankara"))  # Avcılar Ankara'da değil
        self.assertIsNone(duzelt("xyzzy"))
        self.assertIsNone(duzelt(""))
        self.assertIsNone(duzelt("   ,, "))

    def test_posta_kodu_belirsizligi_cozer(self):
        self.assertEqual(self.ad("34315"), "Avcılar, İstanbul")
        self.assertEqual(self.ad("avcilar 34315"), "Avcılar, İstanbul")

    def test_puan_ve_adaylar(self):
        r = duzelt("Avcılar İstanbul")
        self.assertEqual(r.puan, 1.0)
        self.assertLess(duzelt("avcilar").puan, r.puan)
        liste = adaylar("merkez", n=3)
        self.assertEqual(len(liste), 3)
        self.assertTrue(all(a.ilce == "Merkez" for a in liste))

    def test_sozluk(self):
        d = duzelt("Avcilar ist").sozluk()
        self.assertEqual((d["il"], d["plaka"], d["ilce"]), ("İstanbul", 34, "Avcılar"))
        json.dumps(d, ensure_ascii=False)


class OnerTest(unittest.TestCase):
    def test_onek(self):
        self.assertEqual(str(oner("avc")[0]), "Avcılar, İstanbul")
        self.assertEqual(str(oner("ist")[0]), "İstanbul")
        self.assertEqual([str(a) for a in oner("kad", il="İstanbul")], ["Kadıköy, İstanbul"])

    def test_turkce_karakter_duyarsiz(self):
        self.assertEqual(str(oner("CANKAYA")[0]), "Çankaya, Ankara")
        self.assertEqual(str(oner("kadik")[0]), "Kadıköy, İstanbul")

    def test_ilk_harf_ve_n(self):
        sonuc = oner("a", n=5)
        self.assertEqual(len(sonuc), 5)
        self.assertTrue(all(katla(str(x))[0] == "a" for x in sonuc))

    def test_il_icinde_filtre(self):
        sonuc = oner("ku", il="İstanbul")
        self.assertEqual([a.ilce for a in sonuc], ["Küçükçekmece"])
        self.assertTrue(all(a.il == "İstanbul" for a in oner("a", il="İstanbul", n=40)))

    def test_mahalle_tamamlama(self):
        sonuc = oner("gum", il="İstanbul", ilce="Avcılar")
        self.assertEqual(str(sonuc[0]), "Gümüşpala Mah., Avcılar, İstanbul")
        self.assertEqual(sonuc[0].posta_kodu, posta_kodu("İstanbul", "Avcılar", "Gümüşpala")[0])
        # kapsam dışına çıkmaz
        self.assertTrue(all(a.ilce == "Avcılar" for a in oner("a", il="İstanbul", ilce="Avcılar", n=20)))

    def test_yazim_hatasi(self):
        self.assertEqual(str(oner("ankra")[0]), "Ankara")

    def test_bos_ve_bilinmeyen(self):
        self.assertEqual(oner(""), [])
        self.assertEqual(oner("a", il="Atlantis"), [])
        self.assertEqual(oner("a", ilce="Avcılar"), [])  # ilçe, il olmadan kapsam olmaz


class CliTest(unittest.TestCase):
    def test_duzelt(self):
        kod, out, _ = cli("duzelt", "Avcilar", "ist")
        self.assertEqual((kod, out.strip()), (0, "Avcılar, İstanbul"))
        kod, _, err = cli("duzelt", "merkez")
        self.assertEqual(kod, 1)
        self.assertIn("düzeltilemedi", err)

    def test_duzelt_json(self):
        kod, out, _ = cli("duzelt", "--json", "avcilar ist")
        self.assertEqual(kod, 0)
        self.assertEqual(json.loads(out)["plaka"], 34)

    def test_dogrula(self):
        self.assertEqual(cli("dogrula", "--il", "İstanbul", "--ilce", "Avcılar")[0], 0)
        kod, out, _ = cli("dogrula", "--il", "Ankara", "--ilce", "Avcılar")
        self.assertEqual(kod, 1)
        self.assertIn("GEÇERSİZ", out)
        self.assertEqual(cli("dogrula")[0], 2)

    def test_liste_ve_posta(self):
        kod, out, _ = cli("liste")
        self.assertEqual(kod, 0)
        self.assertEqual(len(out.splitlines()), 81)
        self.assertIn("34 İstanbul", out)
        self.assertIn("Avcılar", cli("liste", "istanbul")[1])
        self.assertIn("Ambarlı", cli("liste", "istanbul", "avcilar")[1])
        self.assertEqual(cli("posta", "İstanbul", "Avcılar", "Ambarlı")[1].strip(), "34315")
        self.assertIn("Ambarlı Mah., Avcılar, İstanbul", cli("posta", "34315")[1])
        self.assertEqual(cli("posta", "00000")[0], 1)
        self.assertEqual(cli("liste", "Atlantis")[0], 1)

    def test_oner_ve_bilgi(self):
        self.assertTrue(cli("oner", "kad", "--il", "istanbul")[1].startswith("Kadıköy, İstanbul"))
        self.assertIn("PTT", cli("bilgi")[1])


if __name__ == "__main__":
    unittest.main()
