# Seçilen ayın işlemlerini Excel'de açılabilen bir CSV dosyasına yazar (FG-19).

import csv

from .model import tl_bicimle


class CsvAktarici:
    # Türkçe Excel ';' ayırıcı bekler; BOM'lu UTF-8 Türkçe karakterlerin bozulmamasını sağlar.
    def __init__(self, ayirici=";", kodlama="utf-8-sig"):
        self.ayirici = ayirici
        self.kodlama = kodlama

    # İşlemleri verilen dosyaya yazar ve yazılan satır sayısını döndürür.
    def disaAktar(self, islemler, dosyaYolu):
        with open(dosyaYolu, "w", encoding=self.kodlama, newline="") as f:
            yazici = csv.writer(f, delimiter=self.ayirici)
            yazici.writerow(["Tarih", "Tür", "Kategori", "Açıklama", "Tutar"])
            for i in islemler:
                yazici.writerow([i.tarih.strftime("%d.%m.%Y"), "Gider" if i.giderMi() else "Gelir",
                                 i.kategori, i.aciklama, tl_bicimle(i.tutar)])
        return len(islemler)


# Seçilen ay için önerilen dosya adını döndürür: "2026-11" -> "islemler_2026_11.csv".
def csv_dosya_adi(ay):
    return "islemler_{}.csv".format(ay.replace("-", "_"))
