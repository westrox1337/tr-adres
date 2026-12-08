# tr-adres

Türkiye il, ilçe, mahalle ve posta kodu verisi ile adres araçları. Bağımlılık yok, veri pakette gelir (internet gerekmez).

**Tarayıcıda dene:** https://westrox1337.github.io/tr-adres/

- **Doğrulama:** bu ilçe bu ilde mi? mahalle ilçeye, posta kodu mahalleye uyuyor mu?
- **Türkçe duyarlı otomatik tamamlama:** `avc` → Avcılar, `CANKAYA` → Çankaya, küçük yazım hatalarına tolerans.
- **Düzeltme:** `"Avcilar ist"` → `Avcılar, İstanbul`. Büyük/küçük harf, `ı/i`, `ç ğ ş ö ü` ve ayraç farkı sorun değil.

```python
from tr_adres import duzelt, gecerli, dogrula, oner, ilceler, mahalleler, posta_kodu, posta_kodu_ara, plaka

str(duzelt("Avcilar ist"))             # 'Avcılar, İstanbul'
str(duzelt("KADIKOY/ISTANBUL"))        # 'Kadıköy, İstanbul'
str(duzelt("ist avcilar ambarli mah")) # 'Ambarlı Mah., Avcılar, İstanbul'
duzelt("merkez")                       # None: 51 ilde "Merkez" var, belirsiz
duzelt("Avcılar Ankara")               # None: Avcılar Ankara'da değil

gecerli("istanbul", "avcilar")                     # True
gecerli("Ankara", "Avcılar")                       # False
dogrula("Ankara", "Avcılar")                       # ["'Avcılar' ilçesi Ankara ilinde değil; İstanbul ilinde"]
gecerli("İstanbul", "Avcılar", "Ambarlı", "34315") # True

[str(a) for a in oner("kad", il="İstanbul")]       # ['Kadıköy, İstanbul']
[str(a) for a in oner("gum", il="İstanbul", ilce="Avcılar")]  # ['Gümüşpala Mah., Avcılar, İstanbul']

ilceler("İstanbul")[:3]                # ['Adalar', 'Arnavutköy', 'Ataşehir']
mahalleler("İstanbul", "Avcılar")[:3]  # ['Ambarlı', 'Cihangir', 'Denizköşkler']
posta_kodu("İstanbul", "Avcılar", "Ambarlı")  # ['34315']
posta_kodu_ara("34315")                # Avcılar'daki bu kodu paylaşan tüm mahalleler
plaka("İstanbul")                      # 34
```

`duzelt` ve `oner` bir `Adres` döndürür: `il`, `plaka`, `ilce`, `mahalle`, `koy`, `posta_kodlari`, `posta_kodu`, `puan`
(0-1 arası eşleşme güveni) alanları vardır; `str(adres)` resmi yazımı, `adres.sozluk()` JSON'a uygun sözlüğü verir.

## Nasıl çalışır

`duzelt`, metni sözcüklere böler, `mah`, `sok`, `cad`, `no` gibi adres sözcüklerini atar ve metindeki 1-4 sözcüklük
parçaları 81 il ve 973 ilçe adıyla karşılaştırır (katlanmış yazım, önek, sözcük başı ve küçük yazım hatası).
Sonra il ve ilçenin birbiriyle tutarlı olduğu çiftleri puanlar:

| Girdi | Sonuç |
|---|---|
| ilçe + il (`Avcilar ist`) | en yüksek puan, `ist` önek olarak yeter |
| yalnızca ilçe (`avcilar`) | ilçe tek ilde varsa il tamamlanır, puan düşer |
| yalnızca il (`istanbul`) | `ilce=None` |
| ilçe, başka bir ilin adıyla (`Avcılar Ankara`) | **güvenilmez, `None`**; yanlış adresi sessizce "düzeltmez" |
| iki aday birbirine çok yakın (`merkez`, `kar`, `gölbaşı`) | **belirsiz, `None`**; seçenekler için `adaylar("merkez")` |

İlçe bulunduysa kalan sözcüklerden mahalle/köy aranır. 5 haneli bir posta kodu varsa eşleşmeyi güçlendirir; yalnızca
posta kodu yazıldıysa kod tek bir ilçeye (varsa tek mahalleye) aitse o döner.
`dogrula` ise düzeltme yapmaz: yalnızca harf büyüklüğü ve Türkçe karakter farkına bakar, `Avcilarr` geçersizdir.
Bu ayrım bilinçli: doğrulama katı, düzeltme esnek.

Günlük dildeki dört il takma adı da tanınır: Antep, Urfa, Maraş, İçel.
Her 973 ilçe, resmi adı ve ASCII-büyük harf yazımıyla kendi iline geri çözülür (testlerde kontrol edilir).

## Komut satırı

```
pip install .
tr-adres duzelt Avcilar ist             # Avcılar, İstanbul
tr-adres duzelt --json "avcilar ist"    # {"il": "İstanbul", "plaka": 34, "ilce": "Avcılar", ...}
tr-adres oner kad --il istanbul         # Kadıköy, İstanbul
tr-adres dogrula --il Ankara --ilce Avcılar
# GEÇERSİZ: 'Avcılar' ilçesi Ankara ilinde değil; İstanbul ilinde
tr-adres liste                          # 81 il, plaka sırasıyla
tr-adres liste istanbul                 # ilçeler
tr-adres liste istanbul avcilar         # mahalleler
tr-adres posta İstanbul Avcılar Ambarlı # 34315
tr-adres posta 34315                    # bu koda ait mahalleler
tr-adres bilgi                          # veri kaynağı, tarihi, sayılar
```

`duzelt` düzeltemezse ve `dogrula` geçersiz bulursa çıkış kodu 1 olur (betiklerde kullanılabilir).

## Veri

| | |
|---|---|
| Kaynak | PTT Posta Kodu Sorgulama, <https://www.ptt.gov.tr/posta-kodu> |
| Veri tarihi | 26 Kasım 2026 |
| Kapsam | 81 il, 973 ilçe, **72.434 mahalle ve köy** (33.434 mahalle, 39.000 köy), her birinin posta kodu |
| Aracı | [nesetdemir/il_ilce_mahalle](https://github.com/nesetdemir/il_ilce_mahalle), commit `71b91c8`: PTT'nin güncel sorgulama servisinden derlenmiş JSON |
| Biçim | `tr_adres/veri/adres.json.gz` (yaklaşık 460 KB) |

Bu repo veriyi değiştirmez, yalnızca küçültür: `scripts/veri_uret.py` yukarı akış JSON'unu sıkıştırılmış dosyaya çevirir,
hiçbir kayıt eklenmez ya da düzeltilmez. Yukarı akış depo, PTT'nin büyük harfli yazımını Türkçe kurallarla düzeltmiş
(`IŞIKLAR` → `Işıklar`, `500 EVLER MAH.` → `500 Evler`); adlar buradaki haliyle gelir.

**Lisans ve kullanım:**
- Kod MIT lisanslıdır (aşağıya bakın).
- **Veri PTT'ye aittir.** PTT bu veri için açık bir lisans yayımlamıyor; yukarı akış depo da veriyi MIT kapsamına
  almıyor, yalnızca PTT'yi kaynak göstermenizi rica ediyor. Burada da veri MIT lisansı altında sunulmaz. Kullanırken
  PTT'yi kaynak gösterin; ticari ürünlerde PTT'nin kullanım koşullarını kendiniz kontrol edin.
- Resmî adres kaydı değildir. Resmî doğrulama için [NVİ Adres Kayıt Sistemi](https://adres.nvi.gov.tr/) esastır.

### Sınırlar

- **Mahalle verisi PTT'nin posta kodu listesindeki kadardır.** Köy ve mahalle ayrı işaretlidir (`Adres.koy`); köyler
  için "Mah." eklenmez. Liste resmî mahalle listesiyle birebir aynı olmak zorunda değil. Sokak, cadde ve kapı numarası **yok**.
- Bir posta kodu birden çok mahalleyi kapsayabilir; bir mahallenin birden çok kodu olabilir (`posta_kodlari` demet,
  `posta_kodu` ilki).
- Aynı ilçede aynı adla geçen kayıtlar yukarı akışta tekilleştirilmiş, posta kodları birleştirilmiştir.
- İdari değişiklikler (yeni ilçe, ad değişikliği) veriye gecikmeyle yansır. Veri tarihine `veri_bilgisi()` ile bakın.
  Yeni veriye geçmek için `scripts/veri_uret.py` yukarı akışın yeni JSON'uyla yeniden çalıştırılır.
- Düzeltme sezgiseldir. Eşleşme güvenini `puan` gösterir; kritik akışlarda `puan` ve `adaylar()` ile kullanıcıya
  seçtirin. Tek harf hatalarını ve eksik sonekleri tolere eder, ama tamamen yanlış yazılmış adı bulamaz.
- Python 3.9 ve üstü. İlk içe aktarma veriyi yükler (yaklaşık 0,2 sn), sonrası bellekte tutulur.

## Test

```
pip install pytest
python -m pytest
```

Testler verinin kendi içinde tutarlılığını (81 il, plakalar 1-81, bilinen ilçe sayıları: İstanbul 39, Ankara 25,
İzmir 30; her kaydın 5 haneli posta kodu), doğrulamayı, düzeltmeyi, otomatik tamamlamayı ve komut satırını kapsar.

Lisans: MIT (kod). Veri için yukarıdaki nota bakın.
