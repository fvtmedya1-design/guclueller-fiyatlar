#!/usr/bin/env python3
"""Güçlü Eller hurda referans fiyatlarını günceller.

Üç kaynak sitedeki yayımlanmış kilo fiyatlarını okur, sitedeki kalemlerle eşleştirir
ve hurda-referans.json dosyasını yazar. Güvenlik kontrollerinden geçmezse dosyaya
dokunmaz ve hata koduyla çıkar (GitHub Actions bu durumda e-posta ile uyarır).

Kullanım:  python3 guncelle.py            (canlı siteleri okur)
           python3 guncelle.py --kuru     (yazmaz, sadece sonucu gösterir)
"""
import html
import json
import re
import sys
import urllib.request
from datetime import datetime, timezone, timedelta

TR = timezone(timedelta(hours=3))
DOSYA = "hurda-referans.json"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"

KAYNAKLAR = {
    "hurdaborsasi": {"name": "Hurda Borsası", "url": "https://hurdaborsasi.org/hurda-fiyatlari/"},
    "ozbatuhan": {"name": "Öz Batuhan", "url": "https://www.ozbatuhangrup.com.tr/hurda-fiyatlari/"},
    "hurdacifirmasi": {"name": "Hurdacı Firması", "url": "https://www.hurdacifirmasi.tr/hurda-fiyatlari/"},
}

# Site kalemi -> [(kaynak, kaynaktaki kalem adı)]
ESLESME = {
    "bakir-soyma": [("ozbatuhan", "Soyma Bakır"), ("hurdacifirmasi", "Parlak bakır (soyma, 1. kalite)")],
    "bakir-lama": [("hurdaborsasi", "Lama Bakır İmalat"), ("ozbatuhan", "Lama Bakır İmalat Artığı")],
    "bakir-boru": [("hurdaborsasi", "Boru Bakır"), ("hurdacifirmasi", "Temiz bakır boru")],
    "bakir-yanik": [("hurdaborsasi", "Yanık Bakır"), ("ozbatuhan", "Yanık Bakır"), ("hurdacifirmasi", "Yanık bakır")],
    "bakir-kirkar": [("ozbatuhan", "Kırkambar"), ("hurdacifirmasi", "Karışık bakır (kırkambar)")],
    "bakir-talas": [("ozbatuhan", "Bakır Talaşı"), ("hurdacifirmasi", "Bakır talaş")],
    "demir-dkp": [("ozbatuhan", "DKP Hurda"), ("hurdacifirmasi", "Temiz hurda demir (DKP)")],
    "demir-ekstra": [("hurdaborsasi", "Ekstra"), ("ozbatuhan", "Ekstra Hurda")],
    "demir-karisik": [("hurdaborsasi", "Toplama"), ("ozbatuhan", "Toplama Hurda"), ("hurdacifirmasi", "2. sınıf hurda demir")],
    "demir-dokum": [("hurdacifirmasi", "Döküm demir (pik)")],
    "demir-talas": [("hurdacifirmasi", "Torna talaşı (1. sınıf)")],
    "aluminyum-tel": [("ozbatuhan", "Tel Alüminyum")],
    "aluminyum-profil": [("hurdaborsasi", "Profil Alüminyum"), ("ozbatuhan", "Alüminyum Boyasız Profil"), ("hurdacifirmasi", "Profil alüminyum (1. sınıf)")],
    "aluminyum-boyali": [("ozbatuhan", "Profil Çıkma Alüminyum (Renkli)"), ("ozbatuhan", "Boyalı Levha Alüminyum")],
    "aluminyum-jant": [("hurdaborsasi", "Jant Alüminyum"), ("ozbatuhan", "Jant Alüminyum"), ("hurdacifirmasi", "Alüminyum jant")],
    "aluminyum-talas": [("hurdaborsasi", "Alüminyum Talaş"), ("ozbatuhan", "Alüminyum Talaş"), ("hurdacifirmasi", "Alüminyum talaş")],
    "kablo-tek": [("hurdaborsasi", "Tek damar Kalın"), ("ozbatuhan", "Tek Damar Kalın")],
    "kablo-nya": [("ozbatuhan", "NYA Kablo")],
    "kablo-ttr": [("ozbatuhan", "TTR Hurda Kablo")],
    "kablo-enerji": [("ozbatuhan", "Yer Altı Enerji Kablosu")],
    "kablo-karisik": [("hurdaborsasi", "Karışık Bakır Kablo"), ("ozbatuhan", "Karışık Bakır Kablo")],
    "pirinc-sari": [("hurdaborsasi", "Sarı Hurda"), ("ozbatuhan", "Sarı Hurda")],
    "pirinc-arais": [("hurdaborsasi", "Pirinç Araiş"), ("ozbatuhan", "Araiş Sarı Ms-64 (Sökülmüş Temiz)")],
    "pirinc-musluk": [("hurdaborsasi", "Musluk"), ("ozbatuhan", "Musluk")],
    "pirinc-radyator": [("ozbatuhan", "Sarı Oto Radyatör Hurda")],
    "pirinc-talas": [("hurdaborsasi", "Sarı Talaşı"), ("ozbatuhan", "Sarı Talaşı")],
    "paslanmaz-304": [("hurdaborsasi", "304 Paslanmaz Krom Hurda"), ("ozbatuhan", "304 Paslanmaz Krom Hurda"), ("hurdacifirmasi", "Paslanmaz 304 (18/10)")],
    "paslanmaz-316": [("hurdaborsasi", "316 Krom Çelik"), ("ozbatuhan", "316 Krom Çelik"), ("hurdacifirmasi", "Paslanmaz 316 (18/10 Mo)")],
    "paslanmaz-karisik": [("ozbatuhan", "Karışık Krom"), ("hurdacifirmasi", "Karışık paslanmaz")],
    "paslanmaz-talas": [("hurdaborsasi", "Krom Talaşı"), ("ozbatuhan", "Krom Talaşı")],
}
GRUPLAR = ["bakir", "demir", "aluminyum", "kablo", "pirinc", "paslanmaz"]

AYLAR = {"ocak": 1, "şubat": 2, "mart": 3, "nisan": 4, "mayıs": 5, "haziran": 6, "temmuz": 7,
         "ağustos": 8, "eylül": 9, "ekim": 10, "kasım": 11, "aralık": 12}


def indir(url):
    istek = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "tr-TR,tr;q=0.9"})
    with urllib.request.urlopen(istek, timeout=40) as yanit:
        return yanit.read().decode("utf-8", "replace")


def metin(s):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s)).split())


def sayi(s):
    m = re.search(r"\d{1,3}(?:\.\d{3})*,\d{1,2}|\d+(?:,\d{1,2})?", s)
    if not m:
        return None
    return float(m.group(0).replace(".", "").replace(",", "."))


def anahtar(ad):
    return " ".join(ad.lower().replace("i̇", "i").split())


def tarih_bul(sayfa):
    t = metin(sayfa)
    m = re.search(r"Son güncelleme:?\s*(\d{1,2})\.(\d{1,2})\.(\d{4})(?:\s+(\d{1,2}):(\d{2}))?", t, re.I)
    if m:
        g, a, y, s, d = m.groups()
        return datetime(int(y), int(a), int(g), int(s or 0), int(d or 0), tzinfo=TR)
    m = re.search(r"Son güncelleme:?\s*(\d{1,2})\s+([A-Za-zçğıöşüÇĞİÖŞÜ]+)\s+(\d{4})(?:,?\s+(\d{1,2}):(\d{2}))?", t, re.I)
    if m:
        g, ay, y, s, d = m.groups()
        no = AYLAR.get(ay.lower().replace("i̇", "i"))
        if no:
            return datetime(int(y), no, int(g), int(s or 0), int(d or 0), tzinfo=TR)
    return None


def oku_hurdaborsasi(sayfa):
    fiyat = {}
    for ad, deger in re.findall(r'class="hb3-row__name"[^>]*>([^<]+)</a>\s*<span class="hb3-row__price">([^<]+)<', sayfa):
        v = sayi(deger)
        if v:
            fiyat.setdefault(anahtar(html.unescape(ad)), v)
    return fiyat


def oku_tablo(sayfa):
    fiyat = {}
    for satir in re.findall(r"<tr[\s\S]*?</tr>", sayfa):
        hucre = [metin(h) for h in re.findall(r"<t[dh][^>]*>([\s\S]*?)</t[dh]>", satir)]
        if len(hucre) >= 2 and "–" not in hucre[1] and " - " not in hucre[1]:
            v = sayi(hucre[1])
            if v:
                fiyat.setdefault(anahtar(hucre[0]), v)
    return fiyat


def main():
    kuru = "--kuru" in sys.argv
    simdi = datetime.now(TR)
    try:
        eski = json.load(open(DOSYA, encoding="utf-8"))
    except Exception:
        eski = {"ranges": {}}

    veriler, tarihler, hatalar = {}, {}, []
    for kid, k in KAYNAKLAR.items():
        try:
            sayfa = indir(k["url"])
            veriler[kid] = oku_hurdaborsasi(sayfa) if kid == "hurdaborsasi" else oku_tablo(sayfa)
            tarihler[kid] = tarih_bul(sayfa) or simdi
            if len(veriler[kid]) < 10:
                hatalar.append(f"{kid}: sadece {len(veriler[kid])} kalem okunabildi")
        except Exception as e:
            hatalar.append(f"{kid}: indirilemedi ({e})")
            veriler[kid] = {}

    araliklar, bulunamayan = {}, []
    for key, liste in ESLESME.items():
        degerler, kaynaklar = [], []
        for kid, ad in liste:
            v = veriler.get(kid, {}).get(anahtar(ad))
            if v:
                degerler.append(v)
                if kid not in kaynaklar:
                    kaynaklar.append(kid)
            else:
                bulunamayan.append(f"{key} <- {kid}: {ad}")
        if degerler:
            araliklar[key] = {"min": round(min(degerler), 2), "max": round(max(degerler), 2), "sourceIds": kaynaklar}

    for g in GRUPLAR:
        alt = [v for k, v in araliklar.items() if k.startswith(g + "-")]
        if alt:
            kaynak = []
            for v in alt:
                for s in v["sourceIds"]:
                    if s not in kaynak:
                        kaynak.append(s)
            araliklar[g] = {"min": min(v["min"] for v in alt), "max": max(v["max"] for v in alt), "sourceIds": kaynak}

    # ---- Güvenlik kontrolleri ----
    sorun = list(hatalar)
    if len([k for k in araliklar if "-" in k]) < 22:
        sorun.append(f"çok az kalem eşleşti ({len(araliklar)})")
    for key, yeni in araliklar.items():
        onceki = (eski.get("ranges") or {}).get(key)
        if onceki:
            for alan in ("min", "max"):
                if onceki[alan] and abs(yeni[alan] - onceki[alan]) / onceki[alan] > 0.35:
                    sorun.append(f"{key} {alan}: {onceki[alan]} -> {yeni[alan]} (%35'ten fazla değişim)")

    kullanilan = sorted({s for v in araliklar.values() for s in v["sourceIds"]})
    sonuc = {
        "currency": "TRY",
        "unit": "kg",
        "status": "verified",
        "source": "Hurda Borsası (harici referans)",
        "sourceUrl": KAYNAKLAR["hurdaborsasi"]["url"],
        "asOf": min(tarihler[k] for k in kullanilan).isoformat() if kullanilan else simdi.isoformat(),
        "method": "Kaynak sitelerde yayımlanmış, eşleşen hurda kalemlerinin kilo fiyatı referanslarıdır; grup aralıkları alt kalemlerden hesaplanır. Teklif değildir. Haftalık otomatik güncellenir.",
        "sources": {k: {"name": KAYNAKLAR[k]["name"], "url": KAYNAKLAR[k]["url"],
                        "asOf": tarihler[k].isoformat(), "dateLabel": f"{tarihler[k].day} {list(AYLAR)[tarihler[k].month-1][:3].capitalize()} {tarihler[k].year}"}
                    for k in kullanilan},
        "ranges": araliklar,
        "checkedOn": simdi.strftime("%Y-%m-%d"),
    }

    print(f"Eşleşen kalem: {len(araliklar)}  Kaynaklar: {', '.join(kullanilan)}")
    for k in sorted(araliklar):
        v = araliklar[k]
        print(f"  {k:20s} {v['min']:>9.2f} – {v['max']:>9.2f}  {','.join(v['sourceIds'])}")
    if bulunamayan:
        print("Bulunamayan eşleşmeler (bilgi):")
        for b in bulunamayan:
            print("  -", b)
    if sorun:
        print("GÜNCELLEME YAPILMADI. Sorunlar:")
        for s in sorun:
            print("  !", s)
        sys.exit(1)
    if kuru:
        print("(kuru çalıştırma: dosya yazılmadı)")
        return
    with open(DOSYA, "w", encoding="utf-8") as f:
        json.dump(sonuc, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"{DOSYA} güncellendi.")
    gecmis_ekle(sonuc)


def gecmis_ekle(sonuc, dosya="gecmis.json", en_fazla=156):
    """Haftalık fiyatları grafik için geçmiş dosyasına ekler (aynı gün varsa günceller)."""
    try:
        g = json.load(open(dosya, encoding="utf-8"))
    except Exception:
        g = {"currency": "TRY", "unit": "kg", "note": "Haftalık referans fiyat geçmişi (min, max). Teklif değildir.", "points": []}
    nokta = {"date": sonuc["checkedOn"], "ranges": {k: [v["min"], v["max"]] for k, v in sonuc["ranges"].items()}}
    g["points"] = [p for p in g["points"] if p["date"] != nokta["date"]] + [nokta]
    g["points"].sort(key=lambda p: p["date"])
    g["points"] = g["points"][-en_fazla:]
    with open(dosya, "w", encoding="utf-8") as f:
        json.dump(g, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"{dosya}: {len(g['points'])} haftalık kayıt.")


if __name__ == "__main__":
    main()
