# İş mantığı katmanı: beş yönetici sınıfı kuralları uygular ve verileri VeriDeposu üzerinden kaydeder.
# Yöneticiler birbirini çağırmaz; sırayı Arayuz belirler (Tasarım Dokümanı, Bölüm 4).

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from .model import (GELIR, GIDER, ROZET_DISIPLINLI, ROZET_DUZENLI, ROZET_HEDEF_AVCISI, SERI_HEDEFI,
                    ButceLimiti, Islem, Kategori, Kullanici, Rozet, TasarrufHedefi,
                    ay_anahtari, onceki_ay, sifre_ozetle, tl_bicimle, tr_kucuk, yeni_tuz, yuvarla)

TUTAR_HATASI = "Tutar 0'dan büyük bir sayı olmalıdır"
TARIH_HATASI = "Tarih GG.AA.YYYY biçiminde geçerli bir tarih olmalıdır"
GIRIS_HATASI = "E-posta veya şifre hatalı"
EPOSTA_DESENI = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
TUTAR_DESENI = re.compile(r"^(\d+|\d{1,3}(\.\d{3})+)(,\d+)?$|^\d+(\.\d+)?$")


class GirdiHatasi(Exception):
    # Hatalı girişi ve hangi alanda olduğunu taşır; arayüz mesajı ilgili alanın altında gösterir (FOG-05).
    # hatalar: birden fazla alan hatalıysa {alan: mesaj}; arayüz hepsini birlikte gösterir.
    def __init__(self, mesaj, alan=None, hatalar=None):
        super().__init__(mesaj)
        self.mesaj = mesaj
        self.alan = alan
        self.hatalar = hatalar or {alan: mesaj}


# Kullanıcının yazdığı tutarı Decimal'e çevirir: "12,5" -> 12.50, "1.000,00" -> 1000.00. Geçersizse GirdiHatasi verir.
def tutar_coz(metin, alan="tutar"):
    if isinstance(metin, Decimal):
        deger = metin
    else:
        s = str(metin).strip().replace(" ", "")
        if not TUTAR_DESENI.match(s):
            raise GirdiHatasi(TUTAR_HATASI, alan)
        if "," in s:
            s = s.replace(".", "").replace(",", ".")
        try:
            deger = Decimal(s)
        except InvalidOperation:
            raise GirdiHatasi(TUTAR_HATASI, alan)
    if not deger.is_finite():
        raise GirdiHatasi(TUTAR_HATASI, alan)
    deger = yuvarla(deger)
    if deger <= 0:
        raise GirdiHatasi(TUTAR_HATASI, alan)
    return deger


# "GG.AA.YYYY" biçimindeki metni tarihe çevirir; date nesnesi verilirse olduğu gibi döndürür.
def tarih_coz(metin, alan="tarih"):
    if isinstance(metin, date):
        return metin
    try:
        return datetime.strptime(str(metin).strip(), "%d.%m.%Y").date()
    except ValueError:
        raise GirdiHatasi(TARIH_HATASI, alan)


class KullaniciYonetici:
    # Kayıt, giriş ve çıkış işlemlerini yürütür (FG-01, FG-02, FG-03).
    def __init__(self, depo):
        self.depo = depo
        self.aktifKullanici = None
        self.oncekiGirisTarihi = None

    # Bilgileri kontrol edip yeni kullanıcı oluşturur; hata varsa ilk hatalı alan için GirdiHatasi verir.
    def kayitOl(self, ad, eposta, sifre):
        ad = (ad or "").strip()
        eposta = (eposta or "").strip()
        sifre = sifre or ""
        if not ad:
            raise GirdiHatasi("Kullanıcı adı boş bırakılamaz", "ad")
        if not EPOSTA_DESENI.match(eposta):
            raise GirdiHatasi("Geçerli bir e-posta adresi girin", "eposta")
        if len(sifre) < 8:
            raise GirdiHatasi("Şifre en az 8 karakter olmalıdır", "sifre")
        if self.depo.kullaniciBul(eposta) is not None:
            raise GirdiHatasi("Bu e-posta adresiyle kayıtlı bir hesap var", "eposta")
        tuz = yeni_tuz()
        self.depo.kullaniciEkle(Kullanici(ad, eposta, self.sifreOzetle(sifre, tuz), tuz))
        self.depo.kaydet()
        return True

    # E-posta ve şifre doğruysa kullanıcıyı aktif yapar ve döndürür; yanlışsa hangisinin yanlış olduğunu söylemez.
    def girisYap(self, eposta, sifre, bugun):
        kullanici = self.depo.kullaniciBul(eposta or "")
        if kullanici is None or not kullanici.sifreDogrula(sifre or ""):
            raise GirdiHatasi(GIRIS_HATASI, "giris")
        self.oncekiGirisTarihi = kullanici.sonGirisTarihi
        kullanici.sonGirisTarihi = bugun
        self.aktifKullanici = kullanici
        self.depo.kaydet()
        return kullanici

    # Aktif kullanıcıyı bırakır; arayüz giriş ekranına döner.
    def cikisYap(self):
        self.aktifKullanici = None

    # Şifrenin özetini alır; şifre dosyaya açık metin yazılmaz (FOG-09).
    def sifreOzetle(self, sifre, tuz):
        return sifre_ozetle(sifre, tuz)


class IslemYonetici:
    # Aktif kullanıcının gelir ve gider işlemlerini yönetir (FG-04 - FG-08).
    def __init__(self, depo, kullanici):
        self.depo = depo
        self.kullanici = kullanici

    # Girdileri doğrulayıp yeni işlem ekler ve dosyaya yazar.
    def islemEkle(self, tur, tutar, kategori, tarih, aciklama=""):
        if tur not in (GELIR, GIDER):
            raise GirdiHatasi("İşlem türü Gelir ya da Gider olmalıdır", "tur")
        tutar, kategori, tarih = self.girdileriDogrula(tutar, kategori, tarih)
        islem = Islem(self.kullanici.yeniKimlik(), tur, tutar, kategori, tarih, (aciklama or "").strip())
        self.kullanici.islemler.append(islem)
        self.depo.kaydet()
        return islem

    # Seçilen işlemin tutarını, kategorisini ve tarihini değiştirir.
    def islemDuzenle(self, islem, tutar, kategori, tarih):
        tutar, kategori, tarih = self.girdileriDogrula(tutar, kategori, tarih)
        islem.guncelle(tutar, kategori, tarih)
        self.depo.kaydet()

    # Seçilen işlemi siler; onay arayüzde istenir.
    def islemSil(self, islem):
        self.kullanici.islemler.remove(islem)
        self.depo.kaydet()

    # İşlemleri en yeni tarih üstte olacak şekilde listeler; kategori ve ay verilirse filtreler.
    def islemleriListele(self, kategori=None, ay=None):
        sonuc = [i for i in self.kullanici.islemler
                 if (kategori is None or i.kategori == kategori)
                 and (ay is None or ay_anahtari(i.tarih) == ay)]
        sonuc.sort(key=lambda i: (i.tarih, i.kimlik), reverse=True)
        return sonuc

    # Kimliği verilen işlemi bulur.
    def islemBul(self, kimlik):
        for i in self.kullanici.islemler:
            if i.kimlik == kimlik:
                return i
        return None

    # Tutar, kategori ve tarihi birlikte kontrol eder; hatalı alanların hepsini tek GirdiHatasi'nda toplar.
    def girdileriDogrula(self, tutar, kategori, tarih):
        hatalar = {}
        sonuc = {}
        for alan, kontrol, deger in (("tutar", self.tutarDogrula, tutar),
                                     ("kategori", self._kategoriDogrula, kategori),
                                     ("tarih", tarih_coz, tarih)):
            try:
                sonuc[alan] = kontrol(deger)
            except GirdiHatasi as h:
                hatalar[alan] = h.mesaj
        if hatalar:
            ilk = next(iter(hatalar))
            raise GirdiHatasi(hatalar[ilk], ilk, hatalar)
        return sonuc["tutar"], sonuc["kategori"], sonuc["tarih"]

    # Tutarı kontrol edip iki basamağa yuvarlanmış Decimal döndürür.
    def tutarDogrula(self, tutar):
        return tutar_coz(tutar)

    # Kategorinin kullanıcının kategorileri arasında olduğunu kontrol eder.
    def _kategoriDogrula(self, kategori):
        for k in self.kullanici.kategoriler:
            if k.ad == kategori:
                return k.ad
        raise GirdiHatasi("Listeden bir kategori seçin", "kategori")


class ButceYonetici:
    # Kategori limitleri, limit uyarısı, aylık özet, kategori dağılımı ve kullanıcı kategorileri (FG-09 - FG-12, FG-18).
    def __init__(self, depo, kullanici):
        self.depo = depo
        self.kullanici = kullanici

    # Kategorinin o aydaki limitini belirler; tutar boşsa limiti kaldırır.
    def limitBelirle(self, kategori, ay, tutar):
        mevcut = self._limitBul(kategori, ay)
        if tutar is None or str(tutar).strip() == "":
            if mevcut is not None:
                self.kullanici.limitler.remove(mevcut)
                self.depo.kaydet()
            return None
        deger = tutar_coz(tutar, "limit")
        if mevcut is None:
            mevcut = ButceLimiti(kategori, ay, deger)
            self.kullanici.limitler.append(mevcut)
        else:
            mevcut.limitTutari = deger
        self.depo.kaydet()
        return mevcut

    # Kategorinin o ayki uyarı seviyesini ve aşım miktarını döndürür; limit yoksa ("YOK", 0,00).
    def limitKontrolEt(self, kategori, ay):
        limit = self._limitBul(kategori, ay)
        if limit is None:
            return ("YOK", yuvarla(0))
        harcama = self.kategoriHarcamasi(kategori, ay)
        return (limit.uyariSeviyesi(harcama), limit.asimMiktari(harcama))

    # Bir kategorinin o aydaki toplam giderini döndürür.
    def kategoriHarcamasi(self, kategori, ay):
        toplam = Decimal("0")
        for i in self.kullanici.islemler:
            if i.giderMi() and i.kategori == kategori and ay_anahtari(i.tarih) == ay:
                toplam += i.tutar
        return yuvarla(toplam)

    # O ay limit girilmiş kategorilerin limit, harcama, seviye ve aşım bilgilerini listeler.
    def limitDurumlari(self, ay):
        sonuc = []
        for limit in self.kullanici.limitler:
            if limit.ay == ay:
                harcama = self.kategoriHarcamasi(limit.kategori, ay)
                sonuc.append({"kategori": limit.kategori, "limit": limit.limitTutari, "harcama": harcama,
                              "seviye": limit.uyariSeviyesi(harcama), "asim": limit.asimMiktari(harcama)})
        return sonuc

    # Seçilen ayın toplam gelirini, toplam giderini ve kalan bakiyesini döndürür (FG-11).
    def aylikOzet(self, ay):
        gelir = Decimal("0")
        gider = Decimal("0")
        for i in self.kullanici.islemler:
            if ay_anahtari(i.tarih) == ay:
                if i.giderMi():
                    gider += i.tutar
                else:
                    gelir += i.tutar
        return {"gelir": yuvarla(gelir), "gider": yuvarla(gider), "kalan": yuvarla(gelir - gider)}

    # Giderlerin kategorilere dağılımını tutar ve yüzde olarak döndürür; yüzdelerin toplamı tam 100,00 olur (FG-12).
    def kategoriDagilimi(self, ay):
        tutarlar = {}
        for i in self.kullanici.islemler:
            if i.giderMi() and ay_anahtari(i.tarih) == ay:
                tutarlar[i.kategori] = tutarlar.get(i.kategori, Decimal("0")) + i.tutar
        toplam = sum(tutarlar.values(), Decimal("0"))
        if toplam == 0:
            return {}
        # Yüzdeleri kuruş hassasiyetinde (yüzde * 100) aşağı yuvarlar, kalan farkı en büyük küsurlulara dağıtır.
        ham = {k: v * 10000 / toplam for k, v in tutarlar.items()}
        tam = {k: int(v) for k, v in ham.items()}
        fark = 10000 - sum(tam.values())
        sira = sorted(ham, key=lambda k: (ham[k] - tam[k], tutarlar[k]), reverse=True)
        for k in sira[:fark]:
            tam[k] += 1
        siralama = sorted(tutarlar, key=lambda k: tutarlar[k], reverse=True)
        return {k: (yuvarla(tutarlar[k]), Decimal(tam[k]) / 100) for k in siralama}

    # Kullanıcının kendi kategorisini ekler; aynı adda kategori varsa eklemez (FG-18).
    def kategoriEkle(self, ad):
        ad = (ad or "").strip()
        if not ad:
            raise GirdiHatasi("Kategori adı boş bırakılamaz", "kategori")
        for k in self.kullanici.kategoriler:
            if k.adEsitMi(ad):
                raise GirdiHatasi("Bu adda bir kategori zaten var", "kategori")
        kategori = Kategori(ad, kullaniciTanimli=True)
        self.kullanici.kategoriler.append(kategori)
        self.depo.kaydet()
        return kategori

    # Kategorinin o aydaki limit nesnesini bulur.
    def _limitBul(self, kategori, ay):
        for limit in self.kullanici.limitler:
            if limit.kategori == kategori and limit.ay == ay:
                return limit
        return None


class HedefYonetici:
    # Tasarruf hedeflerini ve hedeflere para ayırmayı yönetir (FG-13, FG-14).
    def __init__(self, depo, kullanici):
        self.depo = depo
        self.kullanici = kullanici

    # Ad ve hedef tutarla yeni tasarruf hedefi oluşturur.
    def hedefOlustur(self, ad, hedefTutar):
        ad = (ad or "").strip()
        if not ad:
            raise GirdiHatasi("Hedef adı boş bırakılamaz", "ad")
        tutar = tutar_coz(hedefTutar, "hedefTutar")
        hedef = TasarrufHedefi(self.kullanici.yeniKimlik(), ad, tutar)
        self.kullanici.hedefler.append(hedef)
        self.depo.kaydet()
        return hedef

    # Güncel bakiyeden hedefe para ayırır; hedef bu ayırmayla tamamlandıysa True döndürür.
    def hedefeParaAyir(self, hedef, tutar):
        if hedef.tamamlandi:
            raise GirdiHatasi("Bu hedef tamamlandı, para ayrılamaz", "tutar")
        tutar = tutar_coz(tutar)
        if not self.bakiyeYeterliMi(tutar):
            raise GirdiHatasi("Güncel bakiyenizden fazla tutar ayıramazsınız", "tutar")
        if tutar > hedef.kalanTutar():
            raise GirdiHatasi("Bu hedefe en fazla {} TL ayırabilirsiniz".format(tl_bicimle(hedef.kalanTutar())),
                              "tutar")
        tamamlandi = hedef.paraAyir(tutar)
        self.depo.kaydet()
        return tamamlandi

    # Hedefleri oluşturulma sırasıyla listeler.
    def hedefleriListele(self):
        return list(self.kullanici.hedefler)

    # Tutarın güncel bakiyeden küçük ya da eşit olup olmadığını kontrol eder.
    def bakiyeYeterliMi(self, tutar):
        return tutar <= self.kullanici.guncelBakiyeHesapla()


class RozetYonetici:
    # Rozet kurallarını uygular; aynı rozet iki kez verilmez (FG-15, FG-16, FG-17).
    def __init__(self, depo, kullanici):
        self.depo = depo
        self.kullanici = kullanici

    # İşlem eklendikten sonra kayıt serisini günceller; seri 30 güne ulaştıysa Düzenli Kayıtçı rozetini verir.
    def kayitSerisiKontrol(self, bugun):
        seri = self.kullanici.ardisikGunGuncelle(bugun)
        rozet = None
        if seri >= SERI_HEDEFI and not self.kullanici.rozetiVarMi(ROZET_DUZENLI):
            rozet = self.rozetVer(ROZET_DUZENLI, bugun)
        self.depo.kaydet()
        return rozet

    # Hedef tamamlandıysa ve kullanıcının rozeti yoksa Hedef Avcısı rozetini verir.
    def hedefRozetiKontrol(self, hedef, bugun):
        if hedef.tamamlandi and not self.kullanici.rozetiVarMi(ROZET_HEDEF_AVCISI):
            rozet = self.rozetVer(ROZET_HEDEF_AVCISI, bugun)
            self.depo.kaydet()
            return rozet
        return None

    # Verilen ayı değerlendirir: en az bir limit girilmiş ve hiçbiri aşılmamışsa Disiplinli Bütçeci rozetini verir.
    def aySonuKontrol(self, ay, bugun):
        if self.kullanici.rozetiVarMi(ROZET_DISIPLINLI):
            return None
        limitler = [l for l in self.kullanici.limitler if l.ay == ay]
        if not limitler:
            return None
        for limit in limitler:
            harcama = Decimal("0")
            for i in self.kullanici.islemler:
                if i.giderMi() and i.kategori == limit.kategori and ay_anahtari(i.tarih) == ay:
                    harcama += i.tutar
            if limit.uyariSeviyesi(harcama) == "KIRMIZI":
                return None
        rozet = self.rozetVer(ROZET_DISIPLINLI, bugun)
        self.depo.kaydet()
        return rozet

    # Girişte çağrılır: önceki giriş daha eski bir aydaysa bir önceki takvim ayını değerlendirir.
    def giristeAySonuKontrol(self, oncekiGiris, bugun):
        if oncekiGiris is None or ay_anahtari(oncekiGiris) >= ay_anahtari(bugun):
            return None
        return self.aySonuKontrol(onceki_ay(ay_anahtari(bugun)), bugun)

    # Kazanılan rozetleri kazanma sırasıyla listeler.
    def rozetleriListele(self):
        return list(self.kullanici.rozetler)

    # Rozeti oluşturup kullanıcıya ekler.
    def rozetVer(self, ad, bugun):
        rozet = Rozet(ad, bugun)
        self.kullanici.rozetler.append(rozet)
        return rozet
