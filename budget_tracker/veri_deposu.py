# Veri katmanı: bütün kullanıcıları tek bir JSON dosyasında (veri.json) saklar (FOG-02).

import json
import os

from .model import Kullanici


class VeriDeposu:
    # Dosya yolunu alır; dosya açılışta bir kez okunur, veriler bellekte tutulur.
    def __init__(self, dosyaYolu):
        self.dosyaYolu = dosyaYolu
        self.kullanicilar = []

    # Dosyadaki kullanıcıları belleğe yükler; dosya yoksa boş listeyle başlar.
    def yukle(self):
        if not os.path.exists(self.dosyaYolu):
            self.kullanicilar = []
            return
        with open(self.dosyaYolu, "r", encoding="utf-8") as f:
            veri = json.load(f)
        self.kullanicilar = [Kullanici.sozlukten(k) for k in veri.get("kullanicilar", [])]

    # Bellekteki bütün verileri dosyaya yazar. Önce geçici dosyaya yazıp sonra yer değiştirir ki yarım dosya kalmasın.
    def kaydet(self):
        klasor = os.path.dirname(os.path.abspath(self.dosyaYolu))
        os.makedirs(klasor, exist_ok=True)
        gecici = self.dosyaYolu + ".tmp"
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump({"kullanicilar": [k.sozluk() for k in self.kullanicilar]}, f,
                      ensure_ascii=False, indent=1)
        os.replace(gecici, self.dosyaYolu)

    # E-posta adresine göre kullanıcıyı bulur; büyük-küçük harf farkı gözetilmez. Bulamazsa None döndürür.
    def kullaniciBul(self, eposta):
        aranan = eposta.strip().lower()
        for k in self.kullanicilar:
            if k.eposta.lower() == aranan:
                return k
        return None

    # Yeni kullanıcıyı listeye ekler.
    def kullaniciEkle(self, kullanici):
        self.kullanicilar.append(kullanici)
