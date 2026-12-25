# Güçlü Eller – haftalık hurda referans fiyatları

Bu depo, gucluellergeridonusum.com sitesindeki **hurda fiyatları** bölümünün veri kaynağıdır.

- `hurda-referans.json` – Sitenin okuduğu fiyat dosyası.
- `gecmis.json` – Haftalık fiyat geçmişi (sitedeki fiyat grafiği bunu kullanır).
- `guncelle.py` – Kaynak sitelerdeki yayımlanmış kilo fiyatlarını okuyup dosyayı yeniden yazan program.
- `.github/workflows/haftalik-guncelleme.yml` – Programı elle çalıştırmak için (kaynak siteler GitHub sunucularını engellediğinden otomatik zamanlama kapalı).

## Nasıl çalışır?
1. Her cuma Claude oturumundaki zamanlanmış görev `guncelle.py` programını çalıştırır ve sonucu bu depoya gönderir.
2. Program Hurda Borsası, Öz Batuhan ve Hurdacı Firması sayfalarındaki fiyatları okur, sitedeki kalemlerle eşleştirir.
3. Güvenlik kontrolleri: bir kaynak açılmazsa, çok az kalem eşleşirse ya da bir fiyat bir haftada %35'ten fazla değişirse **dosya güncellenmez**, iş başarısız olur ve GitHub hesap sahibine e-posta gönderir.
4. Dosya değiştiyse kaydedilir; site birkaç dakika içinde yeni fiyatları gösterir.

## Elle çalıştırmak
GitHub'da **Actions → Haftalık fiyat güncellemesi → Run workflow**.

Fiyatlar referanstır, Güçlü Eller'in alım fiyatı değildir.

> Not: Sitenin bu dosyayı okuyabilmesi için depo **Public** olmalıdır.
