"""Eşleştirme için Türkçe metin yardımcıları (dışarıya açık API değildir)."""
from __future__ import annotations

import re

_KATLA = str.maketrans("çğıöşüâîûiı", "cgiosuaiuii")
_AYIRAC = re.compile(r"[^0-9a-z]+")

# Adres yazarken kullanılan, il/ilçe/mahalle adı olmayan sözcükler.
DURAK = frozenset(
    "mah mh mahalle mahallesi mahallessi koy koyu ilce ilcesi il ili sehir "
    "sk sok sokak sokagi cd cad cadde caddesi bulvar bulvari blv no kat daire apt apartman "
    "turkiye tr tc".split()
)


def kucuk(metin: str) -> str:
    """Türkçe küçük harf: "IŞIK İZMİR" -> "ışık izmir"."""
    return metin.replace("I", "ı").replace("İ", "i").lower()


def buyuk(metin: str) -> str:
    """Türkçe büyük harf: "ışık izmir" -> "IŞIK İZMİR"."""
    return metin.replace("i", "İ").replace("ı", "I").upper()


def katla(metin: str) -> str:
    """Büyük/küçük harf ve Türkçe karakter farkını siler: "Çankırı" / "CANKIRI" / "cankiri" -> "cankiri".

    Sözcükler tek boşlukla ayrılır, noktalama atılır ("Mustafa Kemal-Paşa" -> "mustafa kemal pasa").
    """
    s = kucuk(metin).translate(_KATLA)
    return _AYIRAC.sub(" ", s).strip()


def sozcukler(metin: str) -> list[str]:
    return katla(metin).split()


def mesafe(a: str, b: str, sinir: int) -> int:
    """Optimal string alignment (yer değiştirmeyi 1 sayan Damerau-Levenshtein) uzaklığı.

    `sinir`ı aşacağı belli olunca erken çıkar ve sinir + 1 döndürür.
    """
    if a == b:
        return 0
    if abs(len(a) - len(b)) > sinir:
        return sinir + 1
    onceki2: list[int] = []
    onceki = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        simdiki = [i] + [0] * len(b)
        for j, cb in enumerate(b, 1):
            maliyet = 0 if ca == cb else 1
            simdiki[j] = min(onceki[j] + 1, simdiki[j - 1] + 1, onceki[j - 1] + maliyet)
            if i > 1 and j > 1 and ca == b[j - 2] and a[i - 2] == cb:
                simdiki[j] = min(simdiki[j], onceki2[j - 2] + 1)
        if min(simdiki) > sinir:
            return sinir + 1
        onceki2, onceki = onceki, simdiki
    return onceki[-1]


def puan(sorgu: str, aday: str, *, onek_min: int = 3, icerir: bool = False) -> float:
    """Katlanmış `sorgu`nun katlanmış `aday` adına benzerliği, 0 ile 1 arası. Eşleşmezse 0.

    1.0 tam eşleşme; 0.80-0.95 önek ("ist" -> "istanbul") ya da sözcük başı ("kemal" -> "mustafa kemal pasa");
    0.65-0.85 küçük yazım hatası ("avcilarr", "ankra"); `icerir` açıksa 0.45 içinde geçme.
    """
    if not sorgu or not aday:
        return 0.0
    if sorgu == aday:
        return 1.0
    oran = len(sorgu) / len(aday)
    if len(sorgu) >= onek_min and aday.startswith(sorgu):
        return 0.80 + 0.15 * oran
    if len(sorgu) >= onek_min and (" " + sorgu) in (" " + aday) and " " in aday:
        return 0.70 + 0.10 * oran
    # birleşik yazım: "mustafakemalpasa"
    bos = aday.replace(" ", "")
    if " " in aday and sorgu == bos:
        return 0.97
    n = len(sorgu)
    if n >= 4:
        izin = 1 if n < 8 else 2
        d = mesafe(sorgu, aday, izin)
        if d <= izin:
            return 1.0 - 0.15 * d
        # yazım hatalı önek: "istnbu" ~ "istanbul"
        if len(aday) > n:
            d2 = mesafe(sorgu, aday[:n], izin)
            if d2 <= izin and n >= 5:
                return 0.70 - 0.05 * d2
    if icerir and n >= 3 and sorgu in aday:
        return 0.45
    return 0.0
