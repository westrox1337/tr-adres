"""Yukarı akış JSON'unu (nesetdemir/il_ilce_mahalle, data/il_ilce_mahalle.json) paketin sıkıştırılmış veri
dosyasına çevirir. Yalnızca standart kütüphane kullanır.

    python scripts/veri_uret.py YOL/il_ilce_mahalle.json [--commit SHA]

Veriyi değiştirmez, yalnızca biçimini küçültür: il -> ilçe -> mahalle, her mahalle [ad, tip, posta_kodu].
Çıktı deterministiktir (aynı girdi, aynı bayt).
"""
from __future__ import annotations

import argparse
import gzip
import json
import sys
from pathlib import Path

HEDEF = Path(__file__).resolve().parent.parent / "tr_adres" / "veri" / "adres.json.gz"
KAYNAK_REPO = "https://github.com/nesetdemir/il_ilce_mahalle"


def donustur(ham: dict, commit: str | None) -> dict:
    iller = []
    for il in ham["iller"]:
        ilceler = []
        for ilce in il["ilceler"]:
            mah = [[m["ad"], 1 if m["tip"] == "koy" else 0, m["posta_kodu"]] for m in ilce["mahalleler"]]
            ilceler.append([ilce["ad"], mah])
        iller.append([il["plaka"], il["ad"], ilceler])
    return {
        "kaynak": ham["kaynak"],
        "tarih": ham["tarih"],
        "araci": KAYNAK_REPO + (f"@{commit}" if commit else ""),
        "iller": iller,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("girdi", type=Path)
    p.add_argument("--commit", help="yukarı akış deposunun commit SHA'sı (veri dosyasına yazılır)")
    a = p.parse_args(argv)
    ham = json.loads(a.girdi.read_text(encoding="utf-8"))
    veri = donustur(ham, a.commit)
    govde = json.dumps(veri, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    HEDEF.parent.mkdir(parents=True, exist_ok=True)
    with open(HEDEF, "wb") as f, gzip.GzipFile(filename="", mode="wb", fileobj=f, compresslevel=9, mtime=0) as gz:
        gz.write(govde)
    n_il = len(veri["iller"])
    n_ilce = sum(len(i[2]) for i in veri["iller"])
    n_mah = sum(len(c[1]) for i in veri["iller"] for c in i[2])
    print(f"{HEDEF}: {n_il} il, {n_ilce} ilçe, {n_mah} mahalle/köy, {HEDEF.stat().st_size / 1024:.0f} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
