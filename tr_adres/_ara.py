"""Karışık adres metnini il/ilçe/mahalle adaylarına çeviren eşleştirici (dışarıya açık API değildir)."""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from ._metin import DURAK, puan, sozcukler
from ._veri import Il, Ilce, Mahalle, Veri, sira_anahtari
from ._veri import TAKMA_AD

Span = Tuple[int, int, str]  # sozcuk aralığı [i, j) ve birleşik metni
MAX_SOZCUK = 4

# Bir il/ilçe adayının "güvenilir" sayılması için gereken en düşük benzerlik.
ESIK = 0.65
MAHALLE_ESIK = 0.75


class Aday:
    __slots__ = ("il", "ilce", "mahalle", "puan")

    def __init__(self, il: Il, ilce: Optional[Ilce], mahalle: Optional[Mahalle], puan_: float) -> None:
        self.il, self.ilce, self.mahalle, self.puan = il, ilce, mahalle, puan_


def _aralar(sozcuk: List[str], rakamli_olur: bool) -> List[Span]:
    cikti = []
    for i in range(len(sozcuk)):
        for j in range(i + 1, min(len(sozcuk), i + MAX_SOZCUK) + 1):
            parca = sozcuk[i:j]
            if not rakamli_olur and any(any(c.isdigit() for c in p) for p in parca):
                continue
            cikti.append((i, j, " ".join(parca)))
    return cikti


def _ayrik(a: Optional[Span], b: Optional[Span]) -> bool:
    return a is None or b is None or a[1] <= b[0] or b[1] <= a[0]


def _en_iyi(anahtarlar: Tuple[str, ...], aralar: List[Span], onek_min: int, icerir: bool,
            yasak: Optional[List[Span]] = None) -> Tuple[float, Optional[Span]]:
    en, en_aralik = 0.0, None
    for ar in aralar:
        if yasak and not all(_ayrik(ar, y) for y in yasak):
            continue
        for k in anahtarlar:
            p = puan(ar[2], k, onek_min=onek_min, icerir=icerir)
            if p > en or (p == en and p > 0 and en_aralik is not None and (ar[1] - ar[0]) > (en_aralik[1] - en_aralik[0])):
                en, en_aralik = p, ar
    return en, en_aralik


def _mahalle_sirala(ilce: Ilce, aralar: List[Span], yasak: List[Span], onek_min: int, icerir: bool,
                    posta: Optional[str]) -> List[Tuple[float, Mahalle]]:
    sonuc = []
    for m in ilce.mahalleler:
        p, _ = _en_iyi(m.anahtarlar, aralar, onek_min, icerir, yasak)
        if posta and p > 0 and posta in m.posta_kodlari:
            p = min(1.0, p + 0.1)
        if p > 0:
            sonuc.append((p, m))
    sonuc.sort(key=lambda t: (-t[0], sira_anahtari(t[1].ad)))
    return sonuc


def adaylar(veri: Veri, metin: str, *, il: Optional[Il] = None, ilce: Optional[Ilce] = None,
            onek_min: int = 3, otomatik_tamamla: bool = False, n: int = 5) -> List[Aday]:
    """`metin` için puanlı adaylar, en iyisi başta. `il`/`ilce` verilirse arama o kapsamla sınırlanır."""
    sozcuk = [t for t in sozcukler(metin) if t not in DURAK]
    if not sozcuk:
        return []
    icerir = otomatik_tamamla
    posta = next((t for t in sozcuk if len(t) == 5 and t.isdigit() and t in veri.posta), None)

    # Yalnızca posta kodu yazıldıysa: kod tek bir ilçeye/mahalleye aitse onu, değilse belirsiz adayları döndür.
    if posta and len(sozcuk) == 1 and ilce is None and il is None:
        yerler = veri.posta[posta]
        ilceler: Dict[int, Ilce] = {id(c): c for c, _ in yerler}
        if len(ilceler) == 1:
            c = next(iter(ilceler.values()))
            ms = [m for _, m in yerler]
            return [Aday(c.il, c, ms[0] if len(ms) == 1 else None, 0.9)]
        return [Aday(c.il, c, None, 0.7) for c in sorted(ilceler.values(), key=lambda c: (c.il.plaka, sira_anahtari(c.ad)))][:n]

    # İlçe de verilmişse yalnızca mahalle aranır (otomatik tamamlama, mahalle formu).
    if ilce is not None:
        aralar = _aralar(sozcuk, True)
        sirali = _mahalle_sirala(ilce, aralar, [], onek_min, icerir, posta)
        return [Aday(ilce.il, ilce, m, p) for p, m in sirali[:n]]

    il_aralar = _aralar(sozcuk, False)
    tum_aralar = _aralar(sozcuk, True)

    # 1) İl eşleşmeleri
    il_puan: Dict[int, Tuple[float, Optional[Span]]] = {}
    for x in ([il] if il is not None else veri.iller):
        p, ar = _en_iyi((x.anahtar,), il_aralar, onek_min, icerir)
        for takma, pl in TAKMA_AD.items():  # "antep", "urfa"; tek harfli yarım girdide devreye girmez
            if pl == x.plaka:
                p2, ar2 = _en_iyi((takma,), [a for a in il_aralar if len(a[2]) >= 3], onek_min, icerir)
                if p2 > p:
                    p, ar = p2, ar2
        if p > 0:
            il_puan[x.plaka] = (p, ar)

    # 2) İlçe eşleşmeleri (il biliniyorsa yalnızca o ilin ilçeleri)
    kapsam = il.ilceler if il is not None else veri.tum_ilceler
    ilce_puan: List[Tuple[float, Optional[Span], Ilce]] = []
    for c in kapsam:
        p, ar = _en_iyi((c.anahtar,), il_aralar, onek_min, icerir)
        if p > 0:
            ilce_puan.append((p, ar, c))

    # Başka bir ilin açıkça yazılıp yazılmadığı (çelişki cezası için)
    belirgin_il = [(plaka, ar) for plaka, (p, ar) in il_puan.items() if p >= 0.8]

    cikti: List[Aday] = []
    ilce_araligi: Dict[Tuple[int, str], Optional[Span]] = {}
    for p_c, ar_c, c in ilce_puan:
        if p_c < (ESIK if not otomatik_tamamla else 0.4):
            continue
        p_i, ar_i = il_puan.get(c.il.plaka, (0.0, None))
        if il is not None:
            skor = p_c if p_i == 0 else (p_c + p_i) / 2
        elif p_i > 0 and _ayrik(ar_c, ar_i):
            skor = (p_c + p_i) / 2
        else:
            skor = p_c * 0.8
            if any(plaka != c.il.plaka and _ayrik(ar_c, ar) for plaka, ar in belirgin_il):
                skor *= 0.5
        cikti.append(Aday(c.il, c, None, skor))
        ilce_araligi[(c.il.plaka, c.ad)] = ar_c

    # 3) Yalnızca il
    for plaka, (p_i, ar_i) in il_puan.items():
        if p_i < (ESIK if not otomatik_tamamla else 0.4):
            continue
        engel = any(p_c >= ESIK and _ayrik(ar_c, ar_i) for p_c, ar_c, _ in ilce_puan)
        if otomatik_tamamla or not engel:
            cikti.append(Aday(veri.il_plaka[plaka], None, None, p_i * 0.85))

    # Posta kodu yalnızca metinden gelen eşleşmeyi güçlendirir.
    if posta:
        kodlu = {(c.il.plaka, c.ad) for c, _ in veri.posta[posta]}
        for a in cikti:
            if a.ilce is not None and (a.il.plaka, a.ilce.ad) in kodlu:
                a.puan = min(1.0, a.puan + 0.15)

    cikti.sort(key=lambda a: (-a.puan, a.ilce is None, sira_anahtari(a.ilce.ad if a.ilce else ""),
                              sira_anahtari(a.il.ad)))
    cikti = cikti[:n]

    # 4) Her ilçe adayı için en iyi mahalle (il ve ilçe sözcükleri hariç)
    for a in cikti:
        if a.ilce is None:
            continue
        yasak = [x for x in (ilce_araligi.get((a.il.plaka, a.ilce.ad)), il_puan.get(a.il.plaka, (0, None))[1]) if x]
        sirali = _mahalle_sirala(a.ilce, tum_aralar, yasak, 3, False, posta)
        if sirali and sirali[0][0] >= MAHALLE_ESIK and (len(sirali) == 1 or sirali[0][0] - sirali[1][0] >= 0.02):
            a.mahalle = sirali[0][1]
            a.puan = (a.puan * 2 + sirali[0][0]) / 3
    cikti.sort(key=lambda a: (-a.puan, a.ilce is None, sira_anahtari(a.ilce.ad if a.ilce else ""),
                              sira_anahtari(a.il.ad)))
    return cikti
