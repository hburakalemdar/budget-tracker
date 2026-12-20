# Budget Tracker (Kişisel Bütçe ve Harcama Takip Uygulaması)

BMB 401 Yazılım Mühendisliği dönem projesi, Grup 2.

## Grup
- Burak Halit Alemdar (20237170225): Geliştirici / Tasarımcı
- Ege Emir Çiloğlu (20237170235): Analist / Dokümantasyon Sorumlusu
- Şulenur Koca (20237170233): Test ve Sunum Sorumlusu

## Gerekenler
- Python 3.9 veya üstü (Tkinter ile birlikte gelir). Başka paket gerekmez.
- Testleri çalıştırmak için: `pip install pytest`

## Çalıştırma
```
cd budget-tracker
python3 main.py
```
Veriler `kod/veri.json` dosyasında tutulur. Başka bir dosya için `--veri dosya.json` verilebilir.
Rozetleri ve ay sonunu göstermek için uygulamanın "bugün" saydığı gün değiştirilebilir:
```
python3 main.py --bugun 01.12.2026
```

## Klasörler
- `budget_tracker/model.py`: Kullanici, Islem, Kategori, ButceLimiti, TasarrufHedefi, Rozet
- `budget_tracker/yoneticiler.py`: KullaniciYonetici, IslemYonetici, ButceYonetici, HedefYonetici, RozetYonetici
- `budget_tracker/veri_deposu.py`: VeriDeposu (JSON dosyası)
- `budget_tracker/csv_aktarici.py`: CsvAktarici
- `budget_tracker/arayuz.py`: Arayuz (Tkinter ekranları)
- `testler/`: pytest testleri (test durumu numaralarıyla, TD-01 ...)

## Gereksinimler
Uygulama, gereksinim analizindeki 19 işlevsel gereksinimi (FG-01 … FG-19) karşılar. Bunlar kayıt ve giriş,
gelir/gider işlemleri, kategori limitleri (%80'de sarı, aşımda kırmızı uyarı), tasarruf hedefleri, aylık rapor, CSV
dışa aktarma ve rozetlerdir. Test adları test durumu numarasını taşır (ör. `test_TD47_limitin_tam_yuzde80i`); her test durumunun
hangi gereksinime bağlı olduğu Test Dokümanı'nda yazılıdır.
Ayrıca 13 işlevsel olmayan gereksinim (FOG-01 … FOG-13) vardır; örneğin 10.000 işlem kayıtlıyken ekleme,
listeleme ve aylık özet 1 saniyeden kısa sürmelidir (FOG-06).

## Testler
```
cd budget-tracker
python3 -m pytest -v testler
```

Son test turunda (Sürüm 1.5) 77 testin hepsi geçti: 39 birim testi, 38 sistem testi. Sistem testleri gerçek pencereyi
açtığı için macOS'ta koşuldu; Windows ve Linux'ta denenmedi.
