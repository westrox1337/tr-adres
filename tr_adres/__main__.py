"""Komut satırı: tr-adres duzelt | oner | dogrula | liste | posta | bilgi"""
from __future__ import annotations

import argparse
import json
import sys
from typing import List, Optional

from . import (AdresHatasi, dogrula, duzelt, ilceler, iller, mahalleler, oner, plaka, posta_kodu,
               posta_kodu_ara, veri_bilgisi)


def _yaz_adres(a, json_mi: bool) -> str:
    if json_mi:
        return json.dumps(a.sozluk(), ensure_ascii=False)
    kod = f"  [{', '.join(a.posta_kodlari)}]" if a.posta_kodlari else ""
    return f"{a}{kod}"


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="tr-adres", description="Türkiye il, ilçe, mahalle ve posta kodu araçları.")
    alt = p.add_subparsers(dest="komut", required=True)

    d = alt.add_parser("duzelt", help='dağınık adresi düzeltir: "Avcilar ist" -> "Avcılar, İstanbul"')
    d.add_argument("metin", nargs="+")
    d.add_argument("--json", action="store_true")

    o = alt.add_parser("oner", help="otomatik tamamlama: yarım yazılmış ada uyanlar")
    o.add_argument("metin", nargs="+")
    o.add_argument("--il")
    o.add_argument("--ilce")
    o.add_argument("-n", type=int, default=8, help="en fazla kaç öneri (varsayılan 8)")
    o.add_argument("--json", action="store_true")

    v = alt.add_parser("dogrula", help="il / ilçe / mahalle / posta kodu birbiriyle tutarlı mı (çıkış kodu 0 ya da 1)")
    v.add_argument("--il")
    v.add_argument("--ilce")
    v.add_argument("--mahalle")
    v.add_argument("--posta-kodu", dest="posta")

    ls = alt.add_parser("liste", help="iller; il verilirse ilçeleri; il ve ilçe verilirse mahalleleri")
    ls.add_argument("il", nargs="?")
    ls.add_argument("ilce", nargs="?")

    pk = alt.add_parser("posta", help="posta kodu sorgula: `posta 34315` ya da `posta İstanbul Avcılar [Ambarlı]`")
    pk.add_argument("alan", nargs="+")

    alt.add_parser("bilgi", help="veri kaynağı ve kayıt sayıları")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    for akim in (sys.stdout, sys.stderr):
        if hasattr(akim, "reconfigure"):
            akim.reconfigure(encoding="utf-8")
    a = _parser().parse_args(argv)
    try:
        if a.komut == "duzelt":
            r = duzelt(" ".join(a.metin))
            if r is None:
                print("düzeltilemedi (belirsiz ya da tanınmayan adres)", file=sys.stderr)
                return 1
            print(_yaz_adres(r, a.json))
        elif a.komut == "oner":
            for r in oner(" ".join(a.metin), il=a.il, ilce=a.ilce, n=a.n):
                print(_yaz_adres(r, a.json))
        elif a.komut == "dogrula":
            hatalar = dogrula(a.il, a.ilce, a.mahalle, a.posta)
            if not any((a.il, a.ilce, a.mahalle, a.posta)):
                print("en az bir alan verin: --il, --ilce, --mahalle, --posta-kodu", file=sys.stderr)
                return 2
            if hatalar:
                for h in hatalar:
                    print(f"GEÇERSİZ: {h}")
                return 1
            print("geçerli")
        elif a.komut == "liste":
            if a.il is None:
                for i in iller():
                    print(f"{plaka(i):02d} {i}")
            elif a.ilce is None:
                print("\n".join(ilceler(a.il)))
            else:
                print("\n".join(mahalleler(a.il, a.ilce)))
        elif a.komut == "posta":
            if len(a.alan) == 1 and a.alan[0].isdigit():
                sonuc = posta_kodu_ara(a.alan[0])
                if not sonuc:
                    print("bulunamadı", file=sys.stderr)
                    return 1
                for r in sonuc:
                    print(str(r))
            else:
                il, ilce, *mah = a.alan
                print("\n".join(posta_kodu(il, ilce, " ".join(mah) if mah else None)))
        elif a.komut == "bilgi":
            b = veri_bilgisi()
            print(f"kaynak : {b['kaynak']}\ntarih  : {b['tarih']}\naracı  : {b['araci']}\n"
                  f"kayıt  : {b['il']} il, {b['ilce']} ilçe, {b['mahalle']} mahalle/köy")
    except AdresHatasi as e:
        print(f"hata: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
