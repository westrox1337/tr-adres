"""Paketle gelen sıkıştırılmış adres verisini yükler ve arama dizinini kurar (dışarıya açık API değildir)."""
from __future__ import annotations

import gzip
import json
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from ._metin import DURAK, katla, sozcukler

_DOSYA = Path(__file__).resolve().parent / "veri" / "adres.json.gz"

# Günlük dilde yaygın, resmi olmayan il adları (katlanmış ad -> plaka).
TAKMA_AD = {"antep": 27, "urfa": 63, "maras": 46, "icel": 33}

_SIRA = {h: i for i, h in enumerate("abcçdefgğhıijklmnoöprsştuüvyz")}


def sira_anahtari(metin: str) -> tuple:
    """Türk alfabesine göre sıralama anahtarı."""
    k = metin.replace("I", "ı").replace("İ", "i").lower()
    return tuple(_SIRA.get(h, 100 + ord(h)) for h in k)


def sorgu_anahtari(metin: str) -> str:
    """Kullanıcı girdisini adla karşılaştırmak için katlar ve "mah", "köyü" gibi sözcükleri atar."""
    return " ".join(t for t in sozcukler(metin) if t not in DURAK)


class Mahalle:
    __slots__ = ("ad", "koy", "posta_kodlari", "anahtarlar")

    def __init__(self, ad: str, koy: bool, posta: str) -> None:
        self.ad = ad
        self.koy = koy
        self.posta_kodlari: Tuple[str, ...] = tuple(posta.split(",")) if posta else ()
        tam = katla(ad)
        anahtarlar = [tam]
        for ek in (" koyu", " koy"):
            if tam.endswith(ek):
                anahtarlar.append(tam[: -len(ek)])
        self.anahtarlar = tuple(anahtarlar)


class Ilce:
    __slots__ = ("ad", "anahtar", "il", "_ham", "_mahalleler")

    def __init__(self, ad: str, il: "Il", ham: list) -> None:
        self.ad = ad
        self.anahtar = katla(ad)
        self.il = il
        self._ham = ham
        self._mahalleler: Optional[List[Mahalle]] = None

    @property
    def mahalleler(self) -> List[Mahalle]:
        if self._mahalleler is None:
            self._mahalleler = [Mahalle(m[0], bool(m[1]), m[2]) for m in self._ham]
            self._ham = []
        return self._mahalleler


class Il:
    __slots__ = ("plaka", "ad", "anahtar", "ilceler")

    def __init__(self, plaka: int, ad: str) -> None:
        self.plaka = plaka
        self.ad = ad
        self.anahtar = katla(ad)
        self.ilceler: List[Ilce] = []


class Veri:
    def __init__(self, ham: dict) -> None:
        self.kaynak: str = ham["kaynak"]
        self.tarih: str = ham["tarih"]
        self.araci: str = ham.get("araci", "")
        self.iller: List[Il] = []
        self.il_plaka: Dict[int, Il] = {}
        self.il_anahtar: Dict[str, Il] = {}
        self.tum_ilceler: List[Ilce] = []
        for plaka, ad, ilceler in ham["iller"]:
            il = Il(plaka, ad)
            il.ilceler = [Ilce(c[0], il, c[1]) for c in ilceler]
            self.iller.append(il)
            self.il_plaka[plaka] = il
            self.il_anahtar[il.anahtar] = il
            self.tum_ilceler.extend(il.ilceler)
        self._posta: Optional[Dict[str, List[Tuple[Ilce, Mahalle]]]] = None

    def il_bul(self, ad: object) -> Optional[Il]:
        """Tam (büyük/küçük ve Türkçe karakter farkı gözetmeyen) ad, plaka kodu ya da takma adla il bulur."""
        if isinstance(ad, int) and not isinstance(ad, bool):
            return self.il_plaka.get(ad)
        if not isinstance(ad, str):
            return None
        k = sorgu_anahtari(ad)
        if k.isdigit():
            return self.il_plaka.get(int(k))
        il = self.il_anahtar.get(k)
        if il is None and k in TAKMA_AD:
            il = self.il_plaka[TAKMA_AD[k]]
        return il

    def ilce_bul(self, il: Il, ad: str) -> Optional[Ilce]:
        k = katla(ad)
        for ilce in il.ilceler:
            if ilce.anahtar == k:
                return ilce
        return None

    def mahalle_bul(self, ilce: Ilce, ad: str) -> Optional[Mahalle]:
        tam = katla(ad)
        kisa = sorgu_anahtari(ad)
        for m in ilce.mahalleler:
            if tam in m.anahtarlar or (kisa and kisa in m.anahtarlar):
                return m
        return None

    @property
    def posta(self) -> Dict[str, List[Tuple[Ilce, Mahalle]]]:
        if self._posta is None:
            idx: Dict[str, List[Tuple[Ilce, Mahalle]]] = {}
            for ilce in self.tum_ilceler:
                for m in ilce.mahalleler:
                    for kod in m.posta_kodlari:
                        idx.setdefault(kod, []).append((ilce, m))
            self._posta = idx
        return self._posta


@lru_cache(maxsize=1)
def yukle() -> Veri:
    with gzip.open(_DOSYA, "rt", encoding="utf-8") as f:
        return Veri(json.load(f))
