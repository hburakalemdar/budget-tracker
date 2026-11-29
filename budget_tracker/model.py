# Model sınıfları: Kullanici, Islem, Kategori, ButceLimiti, TasarrufHedefi, Rozet.
# Katmanlar arasında veri taşımak için kullanılır (Tasarım Dokümanı, Şekil 3).

import hashlib
import os
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

KURUS = Decimal("0.01")

GELIR = "GELIR"
GIDER = "GIDER"

HAZIR_KATEGORILER = ["Market", "Kafe", "Ulaşım", "Kira", "Faturalar", "Eğlence", "Burs", "Maaş"]

ROZET_DISIPLINLI = "Disiplinli Bütçeci"
ROZET_HEDEF_AVCISI = "Hedef Avcısı"
ROZET_DUZENLI = "Düzenli Kayıtçı"
ROZET_ACIKLAMALARI = {
    ROZET_DISIPLINLI: "Bir ayı hiçbir kategori limitini aşmadan tamamla.",
    ROZET_HEDEF_AVCISI: "İlk tasarruf hedefini tamamla.",
    ROZET_DUZENLI: "30 gün üst üste en az bir işlem kaydı gir.",
}
SERI_HEDEFI = 30


# Tutarı iki ondalık basamağa yarım yukarı yuvarlar (FOG-01).
def yuvarla(tutar):
    return Decimal(tutar).quantize(KURUS, rounding=ROUND_HALF_UP)


# Tutarı Türkçe biçimde yazar: 1234.5 -> "1.234,50".
def tl_bicimle(tutar):
    metin = "{:,.2f}".format(yuvarla(tutar))
    return metin.replace(",", "X").replace(".", ",").replace("X", ".")


# Türkçe kurallarla küçük harfe çevirir ("İ" -> "i", "I" -> "ı").
def tr_kucuk(metin):
    return metin.replace("İ", "i").replace("I", "ı").lower()


# Bir tarihin ait olduğu ayı "YYYY-AA" biçiminde döndürür.
def ay_anahtari(gun):
    return "{:04d}-{:02d}".format(gun.year, gun.month)


# Verilen aydan bir önceki ayın anahtarını döndürür ("2026-01" -> "2025-12").
def onceki_ay(ay):
    yil, a = int(ay[:4]), int(ay[5:7])
    if a == 1:
        return "{:04d}-12".format(yil - 1)
    return "{:04d}-{:02d}".format(yil, a - 1)


class Kategori:
    # Kategori adını ve kullanıcının mı eklediğini tutar (FG-18).
    def __init__(self, ad, kullaniciTanimli=False):
        self.ad = ad
        self.kullaniciTanimli = kullaniciTanimli

    # Büyük-küçük harf farkı gözetmeden ad karşılaştırır ("Market" ile "market" eşit).
    def adEsitMi(self, ad):
        return tr_kucuk(self.ad.strip()) == tr_kucuk(ad.strip())

    # Nesneyi JSON'a yazılacak sözlüğe çevirir.
    def sozluk(self):
        return {"ad": self.ad, "kullaniciTanimli": self.kullaniciTanimli}

    # JSON'dan okunan sözlükten nesne oluşturur.
    @staticmethod
    def sozlukten(s):
        return Kategori(s["ad"], s.get("kullaniciTanimli", False))


class Islem:
    # Bir gelir ya da gider kaydı. kimlik, listede seçilen işlemi bulmak için kullanılır.
    def __init__(self, kimlik, tur, tutar, kategori, tarih, aciklama=""):
        self.kimlik = kimlik
        self.tur = tur
        self.tutar = yuvarla(tutar)
        self.kategori = kategori
        self.tarih = tarih
        self.aciklama = aciklama

    # İşlemin tutarını, kategorisini ve tarihini değiştirir (FG-05).
    def guncelle(self, tutar, kategori, tarih):
        self.tutar = yuvarla(tutar)
        self.kategori = kategori
        self.tarih = tarih

    # İşlem gider ise True döndürür.
    def giderMi(self):
        return self.tur == GIDER

    # Nesneyi JSON'a yazılacak sözlüğe çevirir; tutar metin olarak saklanır ki kuruş kaybolmasın.
    def sozluk(self):
        return {"kimlik": self.kimlik, "tur": self.tur, "tutar": str(self.tutar),
                "kategori": self.kategori, "tarih": self.tarih.isoformat(),
                "aciklama": self.aciklama}

    # JSON'dan okunan sözlükten nesne oluşturur.
    @staticmethod
    def sozlukten(s):
        return Islem(s["kimlik"], s["tur"], Decimal(s["tutar"]), s["kategori"],
                     date.fromisoformat(s["tarih"]), s.get("aciklama", ""))


class ButceLimiti:
    # Bir kategorinin bir aydaki harcama limiti (FG-09).
    def __init__(self, kategori, ay, limitTutari):
        self.kategori = kategori
        self.ay = ay
        self.limitTutari = yuvarla(limitTutari)

    # Harcamaya göre uyarı seviyesini döndürür: limit geçildiyse KIRMIZI, %80'e ulaştıysa SARI, değilse YOK (FG-10).
    def uyariSeviyesi(self, harcama):
        harcama = yuvarla(harcama)
        if harcama > self.limitTutari:
            return "KIRMIZI"
        if harcama * 100 >= self.limitTutari * 80:
            return "SARI"
        return "YOK"

    # Limitin ne kadar aşıldığını döndürür; aşılmadıysa 0,00.
    def asimMiktari(self, harcama):
        fark = yuvarla(harcama) - self.limitTutari
        return fark if fark > 0 else yuvarla(0)

    # Nesneyi JSON'a yazılacak sözlüğe çevirir.
    def sozluk(self):
        return {"kategori": self.kategori, "ay": self.ay, "limitTutari": str(self.limitTutari)}

    # JSON'dan okunan sözlükten nesne oluşturur.
    @staticmethod
    def sozlukten(s):
        return ButceLimiti(s["kategori"], s["ay"], Decimal(s["limitTutari"]))


class TasarrufHedefi:
    # Kullanıcının biriktirmek istediği tutar ve şu ana kadar ayırdığı para (FG-13).
    def __init__(self, kimlik, ad, hedefTutar, birikenTutar=Decimal("0"), tamamlandi=False):
        self.kimlik = kimlik
        self.ad = ad
        self.hedefTutar = yuvarla(hedefTutar)
        self.birikenTutar = yuvarla(birikenTutar)
        self.tamamlandi = tamamlandi

    # Hedefe para ekler; birikim hedefe ulaşınca hedefi tamamlandı yapar. Hedef bu ayırmayla tamamlandıysa True döndürür.
    def paraAyir(self, tutar):
        self.birikenTutar = yuvarla(self.birikenTutar + tutar)
        if not self.tamamlandi and self.birikenTutar >= self.hedefTutar:
            self.tamamlandi = True
            return True
        return False

    # Hedefe ulaşmak için kalan tutarı döndürür.
    def kalanTutar(self):
        kalan = self.hedefTutar - self.birikenTutar
        return kalan if kalan > 0 else yuvarla(0)

    # Birikmiş tutar / hedef tutar oranını yüzde olarak döndürür (FG-14); 100'ü geçmez.
    def ilerlemeOrani(self):
        oran = float(self.birikenTutar / self.hedefTutar * 100)
        return min(oran, 100.0)

    # Nesneyi JSON'a yazılacak sözlüğe çevirir.
    def sozluk(self):
        return {"kimlik": self.kimlik, "ad": self.ad, "hedefTutar": str(self.hedefTutar),
                "birikenTutar": str(self.birikenTutar), "tamamlandi": self.tamamlandi}

    # JSON'dan okunan sözlükten nesne oluşturur.
    @staticmethod
    def sozlukten(s):
        return TasarrufHedefi(s["kimlik"], s["ad"], Decimal(s["hedefTutar"]),
                              Decimal(s["birikenTutar"]), s["tamamlandi"])


class Rozet:
    # Kullanıcının kazandığı rozet ve kazanma tarihi (FG-15, FG-16, FG-17).
    def __init__(self, ad, kazanmaTarihi, aciklama=None):
        self.ad = ad
        self.aciklama = aciklama or ROZET_ACIKLAMALARI.get(ad, "")
        self.kazanmaTarihi = kazanmaTarihi

    # Rozeti ekranda gösterilecek tek satırlık metne çevirir.
    def bilgiVer(self):
        return "{} - {} tarihinde kazanıldı".format(self.ad, self.kazanmaTarihi.strftime("%d.%m.%Y"))

    # Nesneyi JSON'a yazılacak sözlüğe çevirir.
    def sozluk(self):
        return {"ad": self.ad, "kazanmaTarihi": self.kazanmaTarihi.isoformat()}

    # JSON'dan okunan sözlükten nesne oluşturur.
    @staticmethod
    def sozlukten(s):
        return Rozet(s["ad"], date.fromisoformat(s["kazanmaTarihi"]))


class Kullanici:
    # Kullanıcı bilgileri; işlemleri, kategorileri, limitleri, hedefleri ve rozetleri bileşimle içerir.
    def __init__(self, kullaniciAdi, eposta, sifreOzeti, tuz):
        self.kullaniciAdi = kullaniciAdi
        self.eposta = eposta
        self.sifreOzeti = sifreOzeti
        self.tuz = tuz
        self.ardisikGun = 0
        self.sonKayitTarihi = None
        self.sonGirisTarihi = None
        self.islemler = []
        self.kategoriler = [Kategori(ad) for ad in HAZIR_KATEGORILER]
        self.limitler = []
        self.hedefler = []
        self.rozetler = []
        self.sonKimlik = 0

    # Girilen şifrenin özetini kayıtlı özetle karşılaştırır (FG-02, FOG-09).
    def sifreDogrula(self, sifre):
        return sifre_ozetle(sifre, self.tuz) == self.sifreOzeti

    # Güncel bakiye: tüm gelirler - tüm giderler - hedeflere ayrılan tutarlar. Ayrı saklanmaz, her seferinde hesaplanır.
    def guncelBakiyeHesapla(self):
        bakiye = Decimal("0")
        for islem in self.islemler:
            bakiye += -islem.tutar if islem.giderMi() else islem.tutar
        for hedef in self.hedefler:
            bakiye -= hedef.birikenTutar
        return yuvarla(bakiye)

    # İşlemin girildiği güne göre ardışık kayıt sayacını günceller ve yeni değeri döndürür (FG-17).
    def ardisikGunGuncelle(self, bugun):
        if self.sonKayitTarihi == bugun:
            return self.ardisikGun
        if self.sonKayitTarihi is not None and self.sonKayitTarihi == bugun - timedelta(days=1):
            self.ardisikGun += 1
        else:
            self.ardisikGun = 1
        self.sonKayitTarihi = bugun
        return self.ardisikGun

    # Kullanıcının bu adda rozeti varsa True döndürür; aynı rozet iki kez verilmesin diye kullanılır.
    def rozetiVarMi(self, ad):
        return any(r.ad == ad for r in self.rozetler)

    # Yeni kayıt (işlem, hedef) için benzersiz bir kimlik numarası üretir.
    def yeniKimlik(self):
        self.sonKimlik += 1
        return self.sonKimlik

    # Kullanıcıyı ve bütün kayıtlarını JSON'a yazılacak sözlüğe çevirir.
    def sozluk(self):
        return {
            "kullaniciAdi": self.kullaniciAdi, "eposta": self.eposta,
            "sifreOzeti": self.sifreOzeti, "tuz": self.tuz,
            "ardisikGun": self.ardisikGun,
            "sonKayitTarihi": self.sonKayitTarihi.isoformat() if self.sonKayitTarihi else None,
            "sonGirisTarihi": self.sonGirisTarihi.isoformat() if self.sonGirisTarihi else None,
            "sonKimlik": self.sonKimlik,
            "islemler": [i.sozluk() for i in self.islemler],
            "kategoriler": [k.sozluk() for k in self.kategoriler],
            "limitler": [l.sozluk() for l in self.limitler],
            "hedefler": [h.sozluk() for h in self.hedefler],
            "rozetler": [r.sozluk() for r in self.rozetler],
        }

    # JSON'dan okunan sözlükten kullanıcıyı ve kayıtlarını oluşturur.
    @staticmethod
    def sozlukten(s):
        k = Kullanici(s["kullaniciAdi"], s["eposta"], s["sifreOzeti"], s["tuz"])
        k.ardisikGun = s.get("ardisikGun", 0)
        k.sonKayitTarihi = date.fromisoformat(s["sonKayitTarihi"]) if s.get("sonKayitTarihi") else None
        k.sonGirisTarihi = date.fromisoformat(s["sonGirisTarihi"]) if s.get("sonGirisTarihi") else None
        k.sonKimlik = s.get("sonKimlik", 0)
        k.islemler = [Islem.sozlukten(x) for x in s.get("islemler", [])]
        k.kategoriler = [Kategori.sozlukten(x) for x in s.get("kategoriler", [])]
        k.limitler = [ButceLimiti.sozlukten(x) for x in s.get("limitler", [])]
        k.hedefler = [TasarrufHedefi.sozlukten(x) for x in s.get("hedefler", [])]
        k.rozetler = [Rozet.sozlukten(x) for x in s.get("rozetler", [])]
        return k


# Şifrenin tuzlu PBKDF2 özetini döndürür; şifre dosyaya açık metin yazılmaz (FOG-09).
def sifre_ozetle(sifre, tuz):
    return hashlib.pbkdf2_hmac("sha256", sifre.encode("utf-8"), bytes.fromhex(tuz), 100000).hex()


# Her kullanıcı için rastgele bir tuz üretir.
def yeni_tuz():
    return os.urandom(16).hex()
