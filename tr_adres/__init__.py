"""Türkiye adres verisi ve araçları: il, ilçe, mahalle, posta kodu; doğrulama, otomatik tamamlama ve düzeltme.

    >>> from tr_adres import duzelt, gecerli
    >>> str(duzelt("Avcilar ist"))
    'Avcılar, İstanbul'
    >>> gecerli("İstanbul", "Avcılar")
    True

Veri PTT'nin herkese açık posta kodu servisinden derlenmiştir (ayrıntı için README). Bağımlılık yok.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple, Union

from . import _ara
from ._metin import katla
from ._veri import Il, Ilce, sira_anahtari, yukle

__all__ = [
    "Adres", "AdresHatasi", "iller", "plaka", "il_adi", "ilceler", "mahalleler", "posta_kodu",
    "posta_kodu_ara", "gecerli", "dogrula", "duzelt", "adaylar", "oner", "veri_bilgisi",
]
__version__ = "0.1.0"

# Bir metnin "düzeltildi" sayılması için en düşük puan ve ilk iki aday arasındaki en az fark.
_MIN_PUAN = 0.6
_MIN_FARK = 0.05


class AdresHatasi(ValueError):
    """Bilinmeyen il/ilçe adı gibi geçersiz girdi."""


@dataclass(frozen=True)
class Adres:
    """Eşleşen adres. `ilce` ve `mahalle` metinde bulunamadıysa None."""

    il: str
    plaka: int
    ilce: Optional[str] = None
    mahalle: Optional[str] = None
    koy: bool = False
    posta_kodlari: Tuple[str, ...] = ()
    puan: float = 1.0

    @property
    def posta_kodu(self) -> Optional[str]:
        """Mahalle seçilmişse posta kodu (birden fazlaysa ilki; hepsi `posta_kodlari`nda)."""
        return self.posta_kodlari[0] if self.posta_kodlari else None

    def __str__(self) -> str:
        parcalar = []
        if self.mahalle:
            parcalar.append(self.mahalle if self.koy else f"{self.mahalle} Mah.")
        if self.ilce:
            parcalar.append(self.ilce)
        parcalar.append(self.il)
        return ", ".join(parcalar)

    def sozluk(self) -> Dict[str, object]:
        return {
            "il": self.il, "plaka": self.plaka, "ilce": self.ilce, "mahalle": self.mahalle,
            "koy": self.koy, "posta_kodlari": list(self.posta_kodlari), "puan": round(self.puan, 3),
        }


def _adres(a: "_ara.Aday") -> Adres:
    m = a.mahalle
    return Adres(
        il=a.il.ad, plaka=a.il.plaka, ilce=a.ilce.ad if a.ilce else None,
        mahalle=m.ad if m else None, koy=bool(m and m.koy),
        posta_kodlari=m.posta_kodlari if m else (), puan=round(a.puan, 3),
    )


def _il(ad: Union[str, int]) -> Il:
    il = yukle().il_bul(ad)
    if il is None:
        raise AdresHatasi(f"Bilinmeyen il: {ad!r}")
    return il


def _ilce(il: Union[str, int], ilce: str) -> Ilce:
    i = _il(il)
    c = yukle().ilce_bul(i, ilce)
    if c is None:
        raise AdresHatasi(f"{i.ad} ilinde {ilce!r} adlı ilçe yok")
    return c


def iller() -> List[str]:
    """81 ilin adı, plaka sırasıyla."""
    return [i.ad for i in yukle().iller]


def plaka(il: str) -> Optional[int]:
    """İlin plaka kodu: "İstanbul" -> 34. Bilinmiyorsa None."""
    i = yukle().il_bul(il)
    return i.plaka if i else None


def il_adi(plaka_kodu: int) -> Optional[str]:
    """Plaka kodundan il adı: 34 -> "İstanbul". Bilinmiyorsa None."""
    i = yukle().il_plaka.get(plaka_kodu)
    return i.ad if i else None


def ilceler(il: Union[str, int]) -> List[str]:
    """Bir ilin ilçeleri, Türk alfabesi sırasıyla. `il` ad ya da plaka olabilir; bilinmiyorsa AdresHatasi."""
    return sorted((c.ad for c in _il(il).ilceler), key=sira_anahtari)


def mahalleler(il: Union[str, int], ilce: str) -> List[str]:
    """Bir ilçenin mahalle ve köyleri, Türk alfabesi sırasıyla (köyler "... Köyü" olarak gelir)."""
    return sorted((m.ad for m in _ilce(il, ilce).mahalleler), key=sira_anahtari)


def posta_kodu(il: Union[str, int], ilce: str, mahalle: Optional[str] = None) -> List[str]:
    """Mahalle verilirse onun, verilmezse ilçenin tüm posta kodları (tekrarsız, sıralı)."""
    c = _ilce(il, ilce)
    if mahalle is not None:
        m = yukle().mahalle_bul(c, mahalle)
        if m is None:
            raise AdresHatasi(f"{c.il.ad}, {c.ad} içinde {mahalle!r} adlı mahalle/köy yok")
        return sorted(m.posta_kodlari)
    return sorted({k for m in c.mahalleler for k in m.posta_kodlari})


def posta_kodu_ara(kod: Union[str, int]) -> List[Adres]:
    """Posta koduna ait tüm mahalle/köyler (bir kod birden fazla mahalleyi kapsayabilir)."""
    k = str(kod).strip().zfill(5) if str(kod).strip().isdigit() else str(kod).strip()
    return [
        Adres(c.il.ad, c.il.plaka, c.ad, m.ad, m.koy, m.posta_kodlari)
        for c, m in sorted(yukle().posta.get(k, []), key=lambda t: (t[0].il.plaka, sira_anahtari(t[0].ad), sira_anahtari(t[1].ad)))
    ]


def dogrula(il: Optional[str] = None, ilce: Optional[str] = None, mahalle: Optional[str] = None,
            posta_kodu: Optional[str] = None) -> List[str]:
    """Girilen alanlar birbiriyle tutarlı mı? Sorunları açıklayan Türkçe mesajlar döndürür; liste boşsa geçerli.

    Büyük/küçük harf ve Türkçe karakter farkı sorun sayılmaz ("istanbul", "ISTANBUL", "İstanbul" aynıdır).
    Yazım hatası düzeltilmez, "Avcilarr" geçersizdir; düzeltmek için `duzelt` kullanın.
    """
    v = yukle()
    hatalar: List[str] = []
    i: Optional[Il] = None
    if il:
        i = v.il_bul(il)
        if i is None:
            hatalar.append(f"'{il}' adlı bir il yok" + _oneri_eki(oner(il, n=1)))
    c: Optional[Ilce] = None
    if ilce:
        if i is not None:
            c = v.ilce_bul(i, ilce)
            if c is None:
                baska = [x.il.ad for x in v.tum_ilceler if x.anahtar == katla(ilce)]
                if baska:
                    hatalar.append(f"'{ilce}' ilçesi {i.ad} ilinde değil; {', '.join(baska)} ilinde")
                else:
                    hatalar.append(f"'{ilce}' adlı bir ilçe {i.ad} ilinde yok" + _oneri_eki(oner(ilce, il=i.ad, n=1)))
        elif not il:
            adaylar_ = [x for x in v.tum_ilceler if x.anahtar == katla(ilce)]
            if not adaylar_:
                hatalar.append(f"'{ilce}' adlı bir ilçe yok" + _oneri_eki(oner(ilce, n=1)))
            elif len(adaylar_) == 1:
                c = adaylar_[0]
    if mahalle:
        if c is not None:
            if v.mahalle_bul(c, mahalle) is None:
                hatalar.append(f"'{mahalle}' adlı mahalle/köy {c.ad} ({c.il.ad}) içinde yok"
                               + _oneri_eki(oner(mahalle, il=c.il.ad, ilce=c.ad, n=1)))
        elif i is None and not ilce:
            hatalar.append("mahalle doğrulamak için ilçe de gerekir")
    if posta_kodu:
        kod = str(posta_kodu).strip()
        yerler = v.posta.get(kod)
        if not yerler:
            hatalar.append(f"'{kod}' PTT listesinde yok")
        else:
            if c is not None:
                kodlu = [m for ch, m in yerler if ch is c]
                if not kodlu:
                    hatalar.append(f"{kod} posta kodu {c.ad} ({c.il.ad}) ilçesine ait değil")
                elif mahalle and v.mahalle_bul(c, mahalle) is not None and v.mahalle_bul(c, mahalle) not in kodlu:
                    hatalar.append(f"{kod} posta kodu '{mahalle}' mahallesine ait değil")
            elif i is not None and not any(ch.il is i for ch, _ in yerler):
                hatalar.append(f"{kod} posta kodu {i.ad} iline ait değil")
    return hatalar


def _oneri_eki(oneriler: List[Adres]) -> str:
    return f" (şunu mu demek istediniz: {oneriler[0].mahalle or oneriler[0].ilce or oneriler[0].il}?)" if oneriler else ""


def gecerli(il: Optional[str] = None, ilce: Optional[str] = None, mahalle: Optional[str] = None,
            posta_kodu: Optional[str] = None) -> bool:
    """`dogrula` boş döndüyse True. En az bir alan verilmelidir; hiçbiri verilmezse False."""
    if not any((il, ilce, mahalle, posta_kodu)):
        return False
    return not dogrula(il, ilce, mahalle, posta_kodu)


def adaylar(metin: str, n: int = 5) -> List[Adres]:
    """`duzelt`in baktığı puanlı adayların hepsi, en iyisi başta (belirsiz girdiyi görmek için)."""
    return [_adres(a) for a in _ara.adaylar(yukle(), metin, n=n)]


def duzelt(metin: str) -> Optional[Adres]:
    """Dağınık yazılmış adresi resmi yazımına çevirir; güvenle çevrilemezse None.

    >>> str(duzelt("avcilar ist"))
    'Avcılar, İstanbul'
    >>> str(duzelt("KADIKOY/ISTANBUL"))
    'Kadıköy, İstanbul'

    Yalnızca il yazıldıysa ilçe boş, ilçe tek bir ilde varsa il kendiliğinden tamamlanır. "Merkez" gibi birden
    fazla ilde bulunan bir ilçe ilsiz yazıldıysa belirsizdir ve None döner (`adaylar` ile seçenekleri görün).
    5 haneli bir posta kodu varsa belirsizliği çözmek için kullanılır.
    """
    liste = _ara.adaylar(yukle(), metin, n=3)
    if not liste:
        return None
    ilk = liste[0]
    if ilk.puan < _MIN_PUAN:
        return None
    if len(liste) > 1 and ilk.puan - liste[1].puan < _MIN_FARK:
        return None
    return _adres(ilk)


def oner(metin: str, il: Optional[str] = None, ilce: Optional[str] = None, n: int = 8) -> List[Adres]:
    """Otomatik tamamlama: yarım yazılmış metne uyan il/ilçe ya da mahalleler, en uygun olan başta.

    - `oner("avc")` -> Avcılar, İstanbul ...
    - `oner("kad", il="İstanbul")` -> Kadıköy, İstanbul
    - `oner("amb", il="İstanbul", ilce="Avcılar")` -> Ambarlı Mah., Avcılar, İstanbul
    Harf büyüklüğü, "ı/i" ve Çç Ğğ Şş Öö Üü farkları sorun değil; küçük yazım hatalarına tolerans vardır.
    Verilen il/ilçe bilinmiyorsa boş liste döner.
    """
    v = yukle()
    i = c = None
    if il is not None:
        i = v.il_bul(il)
        if i is None:
            return []
    if ilce is not None:
        if i is None:
            return []
        c = v.ilce_bul(i, ilce)
        if c is None:
            return []
    liste = _ara.adaylar(v, metin, il=i, ilce=c, onek_min=1, otomatik_tamamla=True, n=n)
    return [_adres(a) for a in liste]


def veri_bilgisi() -> Dict[str, object]:
    """Verinin kaynağı, tarihi ve kayıt sayıları."""
    v = yukle()
    return {
        "kaynak": v.kaynak, "tarih": v.tarih, "araci": v.araci,
        "il": len(v.iller), "ilce": len(v.tum_ilceler),
        "mahalle": sum(len(c.mahalleler) for c in v.tum_ilceler),
    }
