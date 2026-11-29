# Test durumları TD-32 ... TD-62 (UC9 - UC15 ve FOG testleri) için pytest testleri.
# Beklentiler test_durumlari.json'daki "beklenen" alanından gelir; kod farklı davranıyorsa test kalır.

import copy
import hashlib
import json
import os
import re
import time
from datetime import date
from decimal import Decimal

from conftest import (Yoneticiler, _tum_bilesenler, alan_bul, alan_kirmizi_mi, arayuz_giris, arayuz_islem_ekle,
                      arayuz_kayit, ekran_yazilari, tablo_satirlari)
from budget_tracker.arayuz import ACIK_KIRMIZI, ACIK_SARI, KIRMIZI, SARI
from budget_tracker.model import (GELIR, GIDER, Islem, ROZET_DISIPLINLI, ROZET_DUZENLI, ROZET_HEDEF_AVCISI,
                                  tl_bicimle)
from budget_tracker.veri_deposu import VeriDeposu
from budget_tracker.yoneticiler import (ButceYonetici, GirdiHatasi, HedefYonetici, IslemYonetici,
                                        KullaniciYonetici, RozetYonetici)

BUGUN = date(2026, 11, 29)


# ---------- ortak yardımcılar ----------

# Uygulamayı açar, ayse@ornek.com'u kaydedip giriş yaptırır.
def giris_yapmis(uygulama, bugun=None, eposta="ayse@ornek.com", sifre="butce2026"):
    a = uygulama(bugun)
    arayuz_kayit(a, "ayse", eposta, sifre)
    assert arayuz_giris(a, eposta, sifre) is True
    return a


# Depoya kullanıcı ekleyip giriş yaptırır ve yöneticilerini döndürür (iki kullanıcılı testler için).
def kullanici_ekle(depo, ad, eposta, sifre, bugun=BUGUN):
    ky = KullaniciYonetici(depo)
    ky.kayitOl(ad, eposta, sifre)
    return Yoneticiler(depo, ky.girisYap(eposta, sifre, bugun))


# Metodu çağırır; GirdiHatasi'nı (sonuc, hata) olarak döndürür, başka istisnayı gözlemleyip yeniden fırlatır.
def dene(gozlem, ad, f, *args, **kwargs):
    try:
        return f(*args, **kwargs), None
    except GirdiHatasi as h:
        return None, h
    except Exception as e:  # beklenmeyen hata: gözlemle ve testi kaldır
        gozlem("{}: beklenmeyen hata {}: {}".format(ad, type(e).__name__, e))
        raise


def hata_metni(h):
    return "hata yok" if h is None else "hata: '{}'".format(h.mesaj)


# Ekrandaki bileşenlerden belirli sınıftakileri listeler.
def bilesenler(a, sinif):
    return [w for w in _tum_bilesenler(a.icerik) if w.winfo_class() == sinif]


def yazi_var(a, parca):
    return any(parca in y for y in ekran_yazilari(a))


# Giriş kutusunun kırmızı çerçeveli olup olmadığını döndürür (kutu bulunamazsa None).
def kirmizi(a, degisken):
    w = alan_bul(a.pencere, degisken)
    return None if w is None else alan_kirmizi_mi(w)


# Raporlar ekranında ayı seçer (ay seçici StringVar'ı + ekranın yenilenmesi) ve ekranda görünen seçimi döndürür.
def rapor_ayi_sec(a, metin):
    a.ekranGoster("Raporlar")
    a.raporAy.set(metin)
    a.ekranGoster("Raporlar")
    return a.raporAy.get()


# Limitler ekranında i. sıradaki kategorinin çubuk rengi (çubuk çizilmemişse None).
def limit_cubuk_rengi(a, sira=0):
    c = bilesenler(a, "Canvas")[sira]
    ogeler = c.find_all()
    return c.itemcget(ogeler[0], "fill") if ogeler else None


# Kullanıcıya doğrudan hedef kurar: ad, hedef tutar, ayrılmış tutar.
def hedef_kur(y, ad, hedef, ayrilan):
    h = y.hedef.hedefOlustur(ad, hedef)
    if ayrilan:
        y.hedef.hedefeParaAyir(h, ayrilan)
    return h


# ---------- TD-32 ... TD-39 ----------

def test_TD32_gideri_olmayan_ay(uygulama, gozlem, ekran_al):
    a = giris_yapmis(uygulama)
    a.islemYonetici.islemEkle(GELIR, "5.000,00", "Burs", "10.12.2026", "Burs")
    a.ekranGoster("Raporlar")
    secilen = rapor_ayi_sec(a, "Aralık 2026")
    ozet = a.raporOzetMetni
    gozlem("Seçilen ay: {}".format(secilen))
    gozlem("Aylık özet: {}".format(ozet))
    grafik = bilesenler(a, "Canvas")
    tablo = bilesenler(a, "Treeview")
    bos = yazi_var(a, "Bu ay gider yok")
    gozlem("Halka grafik sayısı: {}, kategori tablosu sayısı: {}, 'Bu ay gider yok' yazısı: {}".format(
        len(grafik), len(tablo), "var" if bos else "yok"))
    ekran_al(a, "bos_ay")
    assert secilen == "Aralık 2026"
    assert "Toplam Gelir 5.000,00 TL" in ozet
    assert "Toplam Gider 0,00 TL" in ozet
    assert "Kalan Bakiye 5.000,00 TL" in ozet
    assert not grafik and not tablo
    assert bos


def test_TD33_yeni_hedef_olusturma(uygulama, gozlem, ekran_al):
    a = giris_yapmis(uygulama)
    a.ekranGoster("Tasarruf Hedefleri")
    a.hedefAd.set("Laptop")
    a.hedefTutar.set("25.000,00")
    sonuc = a.hedefOlustur()
    hedefler = a.kullanici.hedefler
    gozlem("hedefOlustur() sonucu: {}, hata etiketi: '{}'".format(sonuc, a.hedefHata.get()))
    gozlem("Hedef sayısı: {}".format(len(hedefler)))
    h = hedefler[0] if hedefler else None
    if h:
        cubuklar = [float(str(p.cget("value"))) for p in bilesenler(a, "TProgressbar")]
        gozlem("Hedef: {}, ilerleme %{}, {} / {} TL, kalan {} TL".format(
            h.ad, a.hedefYuzdeleri[h.kimlik], tl_bicimle(h.birikenTutar), tl_bicimle(h.hedefTutar),
            tl_bicimle(h.kalanTutar())))
        gozlem("Ekrandaki ilerleme çubuğu değerleri: {}".format(cubuklar))
        gozlem("Ekranda 'Laptop' yazısı: {}; '%0' yazısı: {}".format(yazi_var(a, "Laptop"), yazi_var(a, "%0")))
    ekran_al(a, "hedef_listede")
    assert sonuc is True and len(hedefler) == 1
    assert h.ad == "Laptop"
    assert yazi_var(a, "Laptop") and yazi_var(a, "%0")
    assert a.hedefYuzdeleri[h.kimlik] == 0
    assert yazi_var(a, "0,00 / 25.000,00 TL   Kalan: 25.000,00 TL")


def test_TD34_bos_ad_ve_gecersiz_hedef_tutari(kullanici_kur, gozlem):
    y = kullanici_kur()
    sonuclar = []
    for ad, tutar in (("", "25.000,00"), ("Laptop", "0"), ("Laptop", "-500")):
        s, h = dene(gozlem, "hedefOlustur({!r}, {!r})".format(ad, tutar), y.hedef.hedefOlustur, ad, tutar)
        sonuclar.append((s, h))
        gozlem("hedefOlustur({!r}, {!r}): {}".format(ad, tutar, hata_metni(h) if h else "hedef oluştu"))
    gozlem("Hedef listesi uzunluğu: {}".format(len(y.hedef.hedefleriListele())))
    assert all(h is not None for _, h in sonuclar)
    assert y.hedef.hedefleriListele() == []


def test_TD35_para_ayirma_ve_yuzde_20_ilerleme(uygulama, gozlem, ekran_al):
    a = giris_yapmis(uygulama)
    a.islemYonetici.islemEkle(GELIR, "8.000,00", "Maaş", "10.11.2026")
    h = a.hedefYonetici.hedefOlustur("Laptop", "25.000,00")
    a.ekranGoster("Tasarruf Hedefleri")
    gozlem("Başlangıç bakiyesi: {} TL, birikmiş: {} TL".format(tl_bicimle(a.kullanici.guncelBakiyeHesapla()),
                                                              tl_bicimle(h.birikenTutar)))
    a.paraAlanlari[h.kimlik].set("5.000,00")
    sonuc = a.paraAyir(h)
    gozlem("paraAyir() sonucu: {}, hata: '{}'".format(sonuc, a.paraHatalari.get(h.kimlik).get()
                                                    if h.kimlik in a.paraHatalari else ""))
    yuzde = a.hedefYuzdeleri.get(h.kimlik)
    gozlem("İlerleme: %{}, birikmiş {} / {} TL, kalan {} TL".format(
        yuzde, tl_bicimle(h.birikenTutar), tl_bicimle(h.hedefTutar), tl_bicimle(h.kalanTutar())))
    gozlem("Ekranda: {}".format(a.ayrilabilirMetni))
    ekran_al(a, "yuzde_20")
    assert sonuc is True
    assert yuzde == 20
    assert yazi_var(a, "%20")
    assert yazi_var(a, "5.000,00 / 25.000,00 TL   Kalan: 20.000,00 TL")
    assert a.ayrilabilirMetni == "Ayrılabilir bakiye: 3.000,00 TL"


def test_TD36_bakiyeden_fazla_para_ayirma(uygulama, gozlem, ekran_al):
    a = giris_yapmis(uygulama)
    a.islemYonetici.islemEkle(GELIR, "8.000,00", "Maaş", "10.11.2026")
    h = a.hedefYonetici.hedefOlustur("Laptop", "25.000,00")
    a.hedefYonetici.hedefeParaAyir(h, "5.000,00")
    a.ekranGoster("Tasarruf Hedefleri")
    gozlem("Başlangıç: bakiye {} TL, birikmiş {} TL".format(tl_bicimle(a.kullanici.guncelBakiyeHesapla()),
                                                          tl_bicimle(h.birikenTutar)))
    a.paraAlanlari[h.kimlik].set("4.000,00")
    sonuc = a.paraAyir(h)
    hata = a.paraHatalari[h.kimlik].get()
    gozlem("paraAyir() sonucu: {}; tutar alanı altındaki yazı: '{}'".format(sonuc, hata))
    ekran_al(a, "bakiye_asimi")
    bakiye = a.kullanici.guncelBakiyeHesapla()
    a.ekranGoster("Tasarruf Hedefleri")
    gozlem("Birikmiş: {} TL; güncel bakiye {} TL; ekran yeniden açılınca: {}".format(
        tl_bicimle(h.birikenTutar), tl_bicimle(bakiye), a.ayrilabilirMetni))
    assert sonuc is False
    assert hata == "Güncel bakiyenizden fazla tutar ayıramazsınız"
    assert h.birikenTutar == Decimal("5000.00")
    assert bakiye == Decimal("3000.00")
    assert a.ayrilabilirMetni == "Ayrılabilir bakiye: 3.000,00 TL"


def test_TD37_bakiye_siniri_tam_bakiye_ve_001_fazla(kullanici_kur, gozlem):
    y = kullanici_kur()
    y.islem.islemEkle(GELIR, "8.000,00", "Maaş", "10.11.2026")
    laptop = hedef_kur(y, "Laptop", "25.000,00", "5.000,00")
    gozlem("Başlangıç bakiyesi: {} TL".format(tl_bicimle(y.kullanici.guncelBakiyeHesapla())))
    kopya = copy.deepcopy(y.kullanici)
    ikinci = HedefYonetici(y.depo, kopya)
    laptop2 = kopya.hedefler[0]
    _, h1 = dene(gozlem, "3.000,01", y.hedef.hedefeParaAyir, laptop, "3.000,01")
    gozlem("3.000,01: {}; birikmiş {} TL".format(hata_metni(h1), tl_bicimle(laptop.birikenTutar)))
    s2, h2 = dene(gozlem, "3.000,00", ikinci.hedefeParaAyir, laptop2, "3.000,00")
    gozlem("3.000,00: {}; birikmiş {} TL, güncel bakiye {} TL".format(
        hata_metni(h2), tl_bicimle(laptop2.birikenTutar), tl_bicimle(kopya.guncelBakiyeHesapla())))
    assert h1 is not None and h1.mesaj == "Güncel bakiyenizden fazla tutar ayıramazsınız"
    assert laptop.birikenTutar == Decimal("5000.00")
    assert h2 is None
    assert laptop2.birikenTutar == Decimal("8000.00")
    assert kopya.guncelBakiyeHesapla() == Decimal("0.00")


def test_TD38_hedefe_kalan_tutar_siniri(kullanici_kur, gozlem):
    y = kullanici_kur()
    y.islem.islemEkle(GELIR, "34.000,00", "Maaş", "10.11.2026")
    laptop = hedef_kur(y, "Laptop", "25.000,00", "24.000,00")
    gozlem("Başlangıç: bakiye {} TL, birikmiş {} TL, kalan {} TL".format(
        tl_bicimle(y.kullanici.guncelBakiyeHesapla()), tl_bicimle(laptop.birikenTutar),
        tl_bicimle(laptop.kalanTutar())))
    _, h1 = dene(gozlem, "1.000,01", y.hedef.hedefeParaAyir, laptop, "1.000,01")
    gozlem("1.000,01: {}; birikmiş {} TL".format(hata_metni(h1), tl_bicimle(laptop.birikenTutar)))
    s2, h2 = dene(gozlem, "1.000,00", y.hedef.hedefeParaAyir, laptop, "1.000,00")
    gozlem("1.000,00: {}, tamamlandı dönüşü: {}; birikmiş {} TL, hedef tamamlandı: {}".format(
        hata_metni(h2), s2, tl_bicimle(laptop.birikenTutar), laptop.tamamlandi))
    assert h1 is not None and h1.mesaj == "Bu hedefe en fazla 1.000,00 TL ayırabilirsiniz"
    assert h2 is None
    assert laptop.birikenTutar == Decimal("25000.00")
    assert laptop.tamamlandi is True


def test_TD39_sifir_tutar_ve_tamamlanmis_hedef(kullanici_kur, gozlem):
    y = kullanici_kur()
    y.islem.islemEkle(GELIR, "12.000,00", "Maaş", "10.11.2026")
    laptop = hedef_kur(y, "Laptop", "25.000,00", "5.000,00")
    tatil = hedef_kur(y, "Tatil", "2.000,00", "2.000,00")
    gozlem("Başlangıç: bakiye {} TL, Laptop {} TL, Tatil {} TL (tamamlandı: {})".format(
        tl_bicimle(y.kullanici.guncelBakiyeHesapla()), tl_bicimle(laptop.birikenTutar),
        tl_bicimle(tatil.birikenTutar), tatil.tamamlandi))
    hatalar = []
    for etiket, hedef, tutar in (("Laptop '0'", laptop, "0"), ("Laptop '-100'", laptop, "-100"),
                                 ("Tatil '100'", tatil, "100")):
        _, h = dene(gozlem, etiket, y.hedef.hedefeParaAyir, hedef, tutar)
        hatalar.append(h)
        gozlem("{}: {}".format(etiket, hata_metni(h) if h else "para ayrıldı"))
    gozlem("Sonda: Laptop {} TL, Tatil {} TL, bakiye {} TL".format(
        tl_bicimle(laptop.birikenTutar), tl_bicimle(tatil.birikenTutar),
        tl_bicimle(y.kullanici.guncelBakiyeHesapla())))
    assert all(h is not None for h in hatalar)
    assert laptop.birikenTutar == Decimal("5000.00")
    assert tatil.birikenTutar == Decimal("2000.00")
    assert y.kullanici.guncelBakiyeHesapla() == Decimal("5000.00")


# ---------- TD-40 ... TD-45 (rozetler) ----------

def test_TD40_rozetler_ekrani(uygulama, gozlem, ekran_al):
    a = giris_yapmis(uygulama)
    a.rozetYonetici.rozetVer(ROZET_HEDEF_AVCISI, date(2026, 11, 20))
    a.kullanici.ardisikGun = 12
    a.kullanici.sonKayitTarihi = BUGUN
    a.depo.kaydet()
    a.ekranGoster("Rozetler")
    satirlar = dict(a.rozetSatirlari)
    for ad, durum in satirlar.items():
        gozlem("{}: {}".format(ad, durum))
    renkler = []
    for c in bilesenler(a, "Canvas"):
        o = c.find_all()
        renkler.append(c.itemcget(o[0], "fill") if o else None)
    gozlem("Rozet simge renkleri (Disiplinli, Hedef Avcısı, Düzenli): {}".format(renkler))
    gozlem("Seri sayacı yazısı var mı ('Kayıt serisi: 12 / 30 gün'): {}".format(
        yazi_var(a, "Kayıt serisi: 12 / 30 gün")))
    ekran_al(a, "rozetler")
    assert satirlar[ROZET_HEDEF_AVCISI] == "Kazanıldı: 20.11.2026"
    assert satirlar[ROZET_DISIPLINLI].startswith("Kilitli")
    assert satirlar[ROZET_DUZENLI].startswith("Kilitli")
    assert len(satirlar[ROZET_DISIPLINLI]) > len("Kilitli: ")
    assert len(satirlar[ROZET_DUZENLI]) > len("Kilitli: ")
    assert renkler[1] == "#1f6b45"
    assert renkler[0] == "#cccccc" and renkler[2] == "#cccccc"
    assert yazi_var(a, "Kayıt serisi: 12 / 30 gün")


def test_TD41_kayit_serisi_siniri_29_30_gun(kullanici_kur, gozlem):
    y = kullanici_kur()
    for gun in range(1, 30):
        y.kullanici.ardisikGunGuncelle(date(2026, 11, gun))
    gozlem("Başlangıç: sayaç {}, rozet sayısı {}".format(y.kullanici.ardisikGun, len(y.kullanici.rozetler)))
    r1, _ = dene(gozlem, "29. gün", y.rozet.kayitSerisiKontrol, date(2026, 11, 29))
    sayac1 = y.kullanici.ardisikGun
    gozlem("1. adım (29.11.2026): sayaç {}, rozet: {}".format(sayac1, r1.ad if r1 else "verilmedi"))
    sayac_guncelle = y.kullanici.ardisikGunGuncelle(date(2026, 11, 30))
    r3, _ = dene(gozlem, "30. gün", y.rozet.kayitSerisiKontrol, date(2026, 11, 30))
    gozlem("3. adım (30.11.2026): sayaç {}, rozet: {}".format(
        y.kullanici.ardisikGun,
        "{} {}".format(r3.ad, r3.kazanmaTarihi.strftime("%d.%m.%Y")) if r3 else "verilmedi"))
    assert sayac1 == 29 and r1 is None
    assert sayac_guncelle == 30 and y.kullanici.ardisikGun == 30
    assert r3 is not None and r3.ad == ROZET_DUZENLI and r3.kazanmaTarihi == date(2026, 11, 30)
    assert y.kullanici.rozetiVarMi(ROZET_DUZENLI)


def test_TD42_ayni_gun_ikinci_kayit(kullanici_kur, gozlem):
    bugun = date(2026, 11, 15)
    y = kullanici_kur(bugun=bugun)
    y.kullanici.ardisikGun = 5
    y.kullanici.sonKayitTarihi = date(2026, 11, 14)
    y.islem.islemEkle(GIDER, "100", "Market", "15.11.2026")
    y.kullanici.ardisikGunGuncelle(bugun)
    sayac1 = y.kullanici.ardisikGun
    gozlem("1. adım (bugün işlem): sayaç {}".format(sayac1))
    y.islem.islemEkle(GIDER, "50", "Market", "10.11.2026")
    y.kullanici.ardisikGunGuncelle(bugun)
    sayac2 = y.kullanici.ardisikGun
    gozlem("2. adım (aynı gün, tarih alanı 10.11.2026): sayaç {}".format(sayac2))
    assert sayac1 == 6
    assert sayac2 == 6


def test_TD43_gun_atlaninca_sayac_sifirlanir(uygulama, gozlem, ekran_al):
    bugun = date(2026, 11, 16)
    a = giris_yapmis(uygulama, bugun=bugun)
    a.kullanici.ardisikGun = 20
    a.kullanici.sonKayitTarihi = date(2026, 11, 14)
    a.islemYonetici.islemEkle(GIDER, "100", "Market", "16.11.2026")
    rozet = a.rozetYonetici.kayitSerisiKontrol(bugun)
    sayac = a.kullanici.ardisikGun
    gozlem("Sayaç: {}, rozet: {}".format(sayac, rozet.ad if rozet else "verilmedi"))
    a.ekranGoster("Ana Sayfa")
    gozlem("Ana Sayfa: {}".format(a.seriMetni))
    ekran_al(a, "seri_1")
    assert sayac == 1
    assert rozet is None and a.kullanici.rozetler == []
    assert a.seriMetni == "Kayıt serisi: 1 / 30 gün"


def test_TD44_disiplinli_butceci_tam_limit_ve_001_asim(depo, uygulama, gozlem, ekran_al):
    for ad, eposta, gider in (("ali", "ali@ornek.com", "1.000,00"), ("veli", "veli@ornek.com", "1.000,01")):
        y = kullanici_ekle(depo, ad, eposta, "butce2026")
        y.butce.limitBelirle("Market", "2026-11", "1.000,00")
        y.islem.islemEkle(GIDER, gider, "Market", "15.11.2026")
    a = uygulama(bugun=date(2026, 12, 1))
    assert arayuz_giris(a, "ali@ornek.com", "butce2026") is True
    bildirim_ali = a.durumMetni.get()
    a.ekranGoster("Rozetler")
    ali = a.rozetSatirlari[ROZET_DISIPLINLI]
    gozlem("ali girişte durum çubuğu: '{}'".format(bildirim_ali))
    gozlem("ali - Disiplinli Bütçeci: {}".format(ali))
    ekran_al(a, "ali_rozet")
    a.cikisYap()
    assert arayuz_giris(a, "veli@ornek.com", "butce2026") is True
    a.ekranGoster("Rozetler")
    veli = a.rozetSatirlari[ROZET_DISIPLINLI]
    gozlem("veli - Disiplinli Bütçeci: {}".format(veli))
    gozlem("veli rozet sayısı: {}".format(len(a.kullanici.rozetler)))
    ekran_al(a, "veli_rozet")
    assert ali == "Kazanıldı: 01.12.2026"
    assert veli.startswith("Kilitli")
    assert a.kullanici.rozetler == []


def test_TD45_hic_limit_girilmemis_ay(kullanici_kur, gozlem):
    y = kullanici_kur(bugun=date(2026, 12, 1))
    y.islem.islemEkle(GIDER, "2.000,00", "Market", "15.11.2026")
    rozet, _ = dene(gozlem, "aySonuKontrol", y.rozet.aySonuKontrol, "2026-11", date(2026, 12, 1))
    gozlem("aySonuKontrol('2026-11') sonucu: {}".format(rozet.ad if rozet else "rozet verilmedi"))
    gozlem("Rozet listesi uzunluğu: {}".format(len(y.rozet.rozetleriListele())))
    assert rozet is None
    assert y.rozet.rozetleriListele() == []


# ---------- TD-46 ... TD-52 (limit uyarıları) ----------

def limitli_kullanici(kullanici_kur):
    y = kullanici_kur()
    y.butce.limitBelirle("Market", "2026-11", "1.000,00")
    return y


def test_TD46_limitin_yuzde80_hemen_alti(kullanici_kur, gozlem):
    y = limitli_kullanici(kullanici_kur)
    y.islem.islemEkle(GIDER, "799,99", "Market", "10.11.2026")
    limit = y.kullanici.limitler[0]
    seviye = limit.uyariSeviyesi(y.butce.kategoriHarcamasi("Market", "2026-11"))
    gozlem("Harcama {} TL, limit {} TL: seviye '{}'".format(
        tl_bicimle(y.butce.kategoriHarcamasi("Market", "2026-11")), tl_bicimle(limit.limitTutari), seviye))
    assert seviye == "YOK"


def test_TD47_limitin_tam_yuzde80i(kullanici_kur, gozlem):
    y = limitli_kullanici(kullanici_kur)
    y.islem.islemEkle(GIDER, "800,00", "Market", "10.11.2026")
    limit = y.kullanici.limitler[0]
    seviye = limit.uyariSeviyesi(y.butce.kategoriHarcamasi("Market", "2026-11"))
    gozlem("Harcama {} TL, limit {} TL: seviye '{}'".format(
        tl_bicimle(y.butce.kategoriHarcamasi("Market", "2026-11")), tl_bicimle(limit.limitTutari), seviye))
    assert seviye == "SARI"


def test_TD48_limite_tam_esit_harcama(kullanici_kur, gozlem):
    y = limitli_kullanici(kullanici_kur)
    y.islem.islemEkle(GIDER, "1.000,00", "Market", "10.11.2026")
    limit = y.kullanici.limitler[0]
    harcama = y.butce.kategoriHarcamasi("Market", "2026-11")
    seviye, asim = limit.uyariSeviyesi(harcama), limit.asimMiktari(harcama)
    gozlem("Harcama {} TL, limit {} TL: seviye '{}', aşım miktarı {} TL".format(
        tl_bicimle(harcama), tl_bicimle(limit.limitTutari), seviye, tl_bicimle(asim)))
    assert seviye == "SARI"
    assert asim == Decimal("0.00")


def test_TD49_limitin_001_asilmasi(kullanici_kur, gozlem):
    y = limitli_kullanici(kullanici_kur)
    y.islem.islemEkle(GIDER, "1.000,01", "Market", "10.11.2026")
    sonuc = y.butce.limitKontrolEt("Market", "2026-11")
    gozlem("limitKontrolEt('Market', '2026-11') sonucu: ('{}', {})".format(sonuc[0], sonuc[1]))
    assert sonuc == ("KIRMIZI", Decimal("0.01"))


def test_TD50_limiti_olmayan_kategori(kullanici_kur, gozlem):
    y = kullanici_kur()
    y.islem.islemEkle(GIDER, "5.000,00", "Eğlence", "10.11.2026")
    sonuc = y.butce.limitKontrolEt("Eğlence", "2026-11")
    gozlem("Eğlence {} TL harcama, limit yok: limitKontrolEt sonucu ('{}', {})".format(
        tl_bicimle(y.butce.kategoriHarcamasi("Eğlence", "2026-11")), sonuc[0], sonuc[1]))
    assert sonuc == ("YOK", Decimal("0.00"))


def test_TD51_limitli_kategoride_gelir_islemi(kullanici_kur, gozlem):
    y = limitli_kullanici(kullanici_kur)
    y.islem.islemEkle(GIDER, "700,00", "Market", "10.11.2026")
    y.islem.islemEkle(GELIR, "500,00", "Market", "12.11.2026")
    sonuc = y.butce.limitKontrolEt("Market", "2026-11")
    harcama = y.butce.kategoriHarcamasi("Market", "2026-11")
    gozlem("limitKontrolEt sonucu: ('{}', {}); Market harcaması {} TL".format(
        sonuc[0], sonuc[1], tl_bicimle(harcama)))
    assert sonuc == ("YOK", Decimal("0.00"))
    assert harcama == Decimal("700.00")


def test_TD52_ekranda_sari_ve_kirmizi_uyari(uygulama, gozlem, ekran_al):
    a = giris_yapmis(uygulama)
    a.butceYonetici.limitBelirle("Market", "2026-11", "1.000,00")
    a.ekranGoster("Ana Sayfa")
    a._yeniIslemAc()
    arayuz_islem_ekle(a, GIDER, "820,00", "Market", "29.11.2026")
    uyari1 = a.sonUyari
    bildirim1 = a.durumMetni.get()
    a.ekranGoster("Ana Sayfa")
    ana1 = list(a.anaUyarilar)
    kutu1 = [w.cget("bg") for w in bilesenler(a, "Label") if w.cget("text") in ana1]
    ekran_al(a, "sari_ana_sayfa")
    a.ekranGoster("Bütçe Limitleri")
    durum1 = a.limitDurumYazilari["Market"]
    renk1 = limit_cubuk_rengi(a)
    gozlem("820,00 sonrası bildirim: '{}'".format(bildirim1))
    gozlem("Ana Sayfa uyarı kutuları: {}; kutu arka plan renkleri: {}".format(ana1, kutu1))
    gozlem("Bütçe Limitleri Market durumu: '{}', çubuk rengi {}".format(durum1, renk1))
    ekran_al(a, "sari_limit_ekrani")
    arayuz_islem_ekle(a, GIDER, "220,00", "Market", "29.11.2026")
    uyari2 = a.sonUyari
    a.ekranGoster("Ana Sayfa")
    ana2 = list(a.anaUyarilar)
    kutu2 = [w.cget("bg") for w in bilesenler(a, "Label") if w.cget("text") in ana2]
    ekran_al(a, "kirmizi_ana_sayfa")
    a.ekranGoster("Bütçe Limitleri")
    durum2 = a.limitDurumYazilari["Market"]
    renk2 = limit_cubuk_rengi(a)
    gozlem("1.040,00 sonrası uyarı: '{}'".format(uyari2))
    gozlem("Ana Sayfa uyarı kutuları: {}; kutu arka plan renkleri: {}".format(ana2, kutu2))
    gozlem("Bütçe Limitleri Market durumu: '{}', çubuk rengi {}".format(durum2, renk2))
    # Sarı kutuda tasarım belgesindeki "%80'e ulaştı" yazısı aranır (Tasarım Dokümanı, Bölüm 7).
    assert kutu1 == [ACIK_SARI] and "%80'e ulaştı" in ana1[0]
    assert durum1 == "%80'e ulaştı"
    assert renk1 == SARI
    assert kutu2 == [ACIK_KIRMIZI] and "40,00 TL aşıldı" in ana2[0]
    assert durum2 == "40,00 TL aşıldı"
    assert renk2 == KIRMIZI


# ---------- TD-53 ... TD-54 (CSV) ----------

def test_TD53_ayin_islemlerini_csv_ye_aktarma(uygulama, gozlem, tmp_path, ekran_al):
    a = giris_yapmis(uygulama)
    a.islemYonetici.islemEkle(GIDER, "450,00", "Market", "15.11.2026", "Haftalık alışveriş")
    a.islemYonetici.islemEkle(GELIR, "5.000,00", "Burs", "01.11.2026", "Burs")
    a.islemYonetici.islemEkle(GIDER, "75,00", "Ulaşım", "10.10.2026", "Ekim yol")
    klasor = tmp_path / "disari"
    klasor.mkdir()
    a.csvKlasoru = str(klasor)
    secilen = rapor_ayi_sec(a, "Kasım 2026")
    yol = a.csvDisaAktar()
    gozlem("Seçilen ay: {}; csvDisaAktar() dönüşü: {}; mesaj: '{}'".format(secilen, yol, a.csvMesaj.get()))
    ekran_al(a, "csv_aktarildi")
    dosyalar = sorted(os.listdir(klasor))
    gozlem("Klasördeki dosyalar: {}".format(dosyalar))
    assert dosyalar == ["islemler_2026_11.csv"]
    ham = (klasor / "islemler_2026_11.csv").read_bytes()
    bom = ham.startswith(b"\xef\xbb\xbf")
    metin = ham.decode("utf-8-sig")
    satirlar = metin.splitlines()
    gozlem("BOM'lu UTF-8: {}".format("evet" if bom else "hayır"))
    gozlem("Dosya satırları: {}".format(satirlar))
    gozlem("Türkçe karakterler okunuyor ('alışveriş' geçiyor): {}".format("alışveriş" in metin))
    assert bom
    assert satirlar[0] == "Tarih;Tür;Kategori;Açıklama;Tutar"
    assert len(satirlar) == 3
    assert all(s.count(";") == 4 for s in satirlar)
    assert not any("Ekim yol" in s for s in satirlar)
    assert any(s.endswith(";450,00") for s in satirlar)
    assert "alışveriş" in metin


def test_TD54_islemi_olmayan_ayi_aktarma(uygulama, gozlem, tmp_path, ekran_al):
    a = giris_yapmis(uygulama)
    # Ocak 2027'de işlem yok; ay seçicinin neyi gösterdiğinin fark edilmesi için Kasım'a bir işlem konur.
    a.islemYonetici.islemEkle(GIDER, "100,00", "Market", "15.11.2026", "Kasım işlemi")
    klasor = tmp_path / "disari"
    klasor.mkdir()
    a.csvKlasoru = str(klasor)
    a.ekranGoster("Raporlar")
    secenekler = list(a._ayHaritasi)
    gozlem("Ay seçicideki aylar: {}".format(secenekler))
    secilen = rapor_ayi_sec(a, "Ocak 2027")
    gozlem("'Ocak 2027' seçilmeye çalışıldı; ekranda seçili ay: {}".format(secilen))
    yol = a.csvDisaAktar()
    gozlem("csvDisaAktar() dönüşü: {}; mesaj: '{}'".format(yol, a.csvMesaj.get()))
    dosyalar = os.listdir(klasor)
    gozlem("Klasördeki dosyalar: {}".format(dosyalar))
    ekran_al(a, "bos_ay_mesaji")
    assert "Ocak 2027" in secenekler
    assert secilen == "Ocak 2027"
    assert dosyalar == []
    assert a.csvMesaj.get() == "Bu ayda dışa aktarılacak işlem yok"


# ---------- TD-55 ... TD-57 (hedef rozeti) ----------

def test_TD55_hedefe_tam_ulasinca_rozet(uygulama, gozlem, ekran_al):
    a = giris_yapmis(uygulama, bugun=date(2026, 11, 20))
    a.islemYonetici.islemEkle(GELIR, "30.000,00", "Maaş", "10.11.2026")
    h = a.hedefYonetici.hedefOlustur("Laptop", "25.000,00")
    a.hedefYonetici.hedefeParaAyir(h, "20.000,00")
    a.ekranGoster("Tasarruf Hedefleri")
    gozlem("Başlangıç: bakiye {} TL, birikmiş {} TL, rozet sayısı {}".format(
        tl_bicimle(a.kullanici.guncelBakiyeHesapla()), tl_bicimle(h.birikenTutar), len(a.kullanici.rozetler)))
    a.paraAlanlari[h.kimlik].set("5.000,00")
    sonuc = a.paraAyir(h)
    tamam_yazisi = yazi_var(a, "Tamamlandı")
    gozlem("paraAyir() sonucu: {}; ilerleme %{}; Tamamlandı yazısı: {}".format(
        sonuc, a.hedefYuzdeleri[h.kimlik], tamam_yazisi))
    gozlem("Durum çubuğu bildirimi: '{}'".format(a.durumMetni.get()))
    ekran_al(a, "hedef_tamamlandi")
    bildirim = a.durumMetni.get()
    a.ekranGoster("Rozetler")
    satir = a.rozetSatirlari[ROZET_HEDEF_AVCISI]
    gozlem("Rozetler ekranında Hedef Avcısı: {}".format(satir))
    ekran_al(a, "rozet_kazanildi")
    assert sonuc is True
    assert a.hedefYuzdeleri[h.kimlik] == 100
    assert h.tamamlandi is True
    assert tamam_yazisi
    assert bildirim != "" and ROZET_HEDEF_AVCISI in bildirim
    assert satir == "Kazanıldı: 20.11.2026"


def test_TD56_hedefe_001_eksik(kullanici_kur, gozlem):
    y = kullanici_kur()
    y.islem.islemEkle(GELIR, "30.000,00", "Maaş", "10.11.2026")
    h = hedef_kur(y, "Laptop", "25.000,00", "20.000,00")
    gozlem("Başlangıç: bakiye {} TL, birikmiş {} TL".format(tl_bicimle(y.kullanici.guncelBakiyeHesapla()),
                                                          tl_bicimle(h.birikenTutar)))
    s, hata = dene(gozlem, "4.999,99", y.hedef.hedefeParaAyir, h, "4.999,99")
    oran = h.ilerlemeOrani()
    rozet, _ = dene(gozlem, "hedefRozetiKontrol", y.rozet.hedefRozetiKontrol, h, BUGUN)
    gozlem("4.999,99 ayrıldı: {}; tamamlandı dönüşü: {}".format(hata_metni(hata), s))
    gozlem("Birikmiş {} TL, kalan {} TL, tamamlandı: {}, ilerlemeOrani() = {}".format(
        tl_bicimle(h.birikenTutar), tl_bicimle(h.kalanTutar()), h.tamamlandi, oran))
    gozlem("hedefRozetiKontrol sonucu: {}".format(rozet.ad if rozet else "rozet verilmedi"))
    assert hata is None and s is False
    assert h.birikenTutar == Decimal("24999.99")
    assert h.tamamlandi is False
    assert h.kalanTutar() == Decimal("0.01")
    assert rozet is None and y.kullanici.rozetler == []


def test_TD57_rozetin_ikinci_kez_verilmemesi(kullanici_kur, gozlem):
    y = kullanici_kur(bugun=date(2026, 11, 25))
    y.islem.islemEkle(GELIR, "7.500,00", "Maaş", "10.11.2026")
    laptop = hedef_kur(y, "Laptop", "5.000,00", "5.000,00")
    y.rozet.rozetVer(ROZET_HEDEF_AVCISI, date(2026, 11, 20))
    tatil = hedef_kur(y, "Tatil", "2.000,00", "1.500,00")
    gozlem("Başlangıç: bakiye {} TL, Tatil birikmiş {} TL, Laptop tamamlandı: {}, rozetler: {}".format(
        tl_bicimle(y.kullanici.guncelBakiyeHesapla()), tl_bicimle(tatil.birikenTutar), laptop.tamamlandi,
        [r.bilgiVer() for r in y.kullanici.rozetler]))
    s, hata = dene(gozlem, "500,00", y.hedef.hedefeParaAyir, tatil, "500,00")
    rozet, _ = dene(gozlem, "hedefRozetiKontrol", y.rozet.hedefRozetiKontrol, tatil, date(2026, 11, 25))
    liste = y.rozet.rozetleriListele()
    gozlem("500,00 ayrıldı: {}; Tatil tamamlandı: {}; hedefRozetiKontrol: {}".format(
        hata_metni(hata), tatil.tamamlandi, rozet.ad if rozet else "yeni rozet verilmedi"))
    gozlem("Rozet listesi: {}".format([r.bilgiVer() for r in liste]))
    assert hata is None and tatil.tamamlandi is True
    assert rozet is None
    assert len(liste) == 1 and liste[0].ad == ROZET_HEDEF_AVCISI
    assert liste[0].kazanmaTarihi == date(2026, 11, 20)


# ---------- TD-58 ... TD-62 (FOG) ----------

def test_TD58_decimal_ile_toplama_dogrulugu(kullanici_kur, gozlem):
    y = kullanici_kur()
    y.islem.islemEkle(GIDER, "0,10", "Kafe", "05.11.2026")
    y.islem.islemEkle(GIDER, "0,20", "Kafe", "05.11.2026")
    ara = y.butce.aylikOzet("2026-11")
    gozlem("0,10 + 0,20 sonrası Toplam Gider: {}".format(ara["gider"]))
    for _ in range(1000):
        y.islem.islemEkle(GIDER, "0,01", "Ulaşım", "06.11.2026")
    ozet = y.butce.aylikOzet("2026-11")
    gozlem("1.000 x 0,01 eklendikten sonra Toplam Gider: {} (tür: {})".format(ozet["gider"], type(ozet["gider"]).__name__))
    gozlem("Kafe harcaması: {}, Ulaşım harcaması: {}".format(
        y.butce.kategoriHarcamasi("Kafe", "2026-11"), y.butce.kategoriHarcamasi("Ulaşım", "2026-11")))
    assert ara["gider"] == Decimal("0.30")
    assert ozet["gider"] == Decimal("10.30")
    assert isinstance(ozet["gider"], Decimal)
    assert all(isinstance(i.tutar, Decimal) for i in y.kullanici.islemler)
    assert str(ozet["gider"]) == "10.30"


def test_TD59_kapatip_acinca_kayitlar(uygulama, gozlem, ekran_al):
    a = giris_yapmis(uygulama)
    a.islemYonetici.islemEkle(GELIR, "30.000,00", "Maaş", "01.11.2026", "Maaş")
    a.islemYonetici.islemEkle(GIDER, "450,00", "Market", "15.11.2026", "Haftalık alışveriş")
    a.islemYonetici.islemEkle(GIDER, "120,00", "Kafe", "16.11.2026", "Kahve")
    a.butceYonetici.limitBelirle("Market", "2026-11", "1.000,00")
    h = a.hedefYonetici.hedefOlustur("Laptop", "25.000,00")
    a.hedefYonetici.hedefeParaAyir(h, "5.000,00")
    a.rozetYonetici.rozetVer(ROZET_DUZENLI, BUGUN)
    a.depo.kaydet()
    a.ekranGoster("Ana Sayfa")
    bakiye_once = a.bakiyeMetni
    a.ekranGoster("İşlemler")
    satirlar_once = tablo_satirlari(a)
    gozlem("Kapatmadan önce: {}; tablo: {}".format(bakiye_once, satirlar_once))
    a.pencere.destroy()  # pencereyi kapatma

    b = uygulama()
    assert arayuz_giris(b, "ayse@ornek.com", "butce2026") is True
    bakiye_sonra = b.bakiyeMetni
    b.ekranGoster("İşlemler")
    satirlar = tablo_satirlari(b)
    b.ekranGoster("Bütçe Limitleri")
    limit = b.limitAlanlari["Market"].get()
    b.ekranGoster("Tasarruf Hedefleri")
    h2 = b.kullanici.hedefler[0] if b.kullanici.hedefler else None
    yuzde = b.hedefYuzdeleri.get(h2.kimlik) if h2 else None
    hedef_yazi = yazi_var(b, "5.000,00 / 25.000,00 TL")
    ekran_al(b, "hedefler")
    b.ekranGoster("Rozetler")
    rozet = b.rozetSatirlari[ROZET_DUZENLI]
    gozlem("Yeniden açılışta {}".format(bakiye_sonra))
    gozlem("İşlemler tablosunda {} satır: {}".format(len(satirlar), satirlar))
    gozlem("Market limiti alanı: {}".format(limit))
    gozlem("Hedef: {} %{}, '5.000,00 / 25.000,00 TL' yazısı: {}".format(
        h2.ad if h2 else None, yuzde, hedef_yazi))
    gozlem("Düzenli Kayıtçı rozeti: {}".format(rozet))
    ekran_al(b, "rozetler")
    assert len(satirlar) == 3 and satirlar == satirlar_once
    assert limit == "1.000,00"
    assert h2 is not None and h2.ad == "Laptop" and yuzde == 20 and hedef_yazi
    assert rozet == "Kazanıldı: 29.11.2026"
    assert bakiye_sonra == bakiye_once


def test_TD60_hatali_girisle_kapanmama(uygulama, gozlem, ekran_al):
    a = giris_yapmis(uygulama)
    a.ekranGoster("İşlemler")
    # 2. adım: tutar ve tarih hatalı
    s2 = arayuz_islem_ekle(a, GIDER, "on beş", "Market", "2026-11-15")
    t2, d2 = a.formTutarHata.get(), a.formTarihHata.get()
    k2 = (kirmizi(a, a.formTutar), kirmizi(a, a.formTarih))
    gozlem("2. adım: Kaydet sonucu {}; Tutar altında: '{}'; Tarih altında: '{}'".format(s2, t2, d2))
    gozlem("2. adım kırmızı çerçeve (Tutar, Tarih): {}".format(k2))
    ekran_al(a, "iki_hata")
    # 3. adım: tutar düzeltildi
    a.formTutar.set("15")
    s3 = a.formuKaydet()
    t3, d3 = a.formTutarHata.get(), a.formTarihHata.get()
    k3 = (kirmizi(a, a.formTutar), kirmizi(a, a.formTarih))
    gozlem("3. adım: Kaydet sonucu {}; Tutar altında: '{}'; Tarih altında: '{}'".format(s3, t3, d3))
    gozlem("3. adım kırmızı çerçeve (Tutar, Tarih): {}".format(k3))
    # 4. adım: tarih düzeltildi
    a.formTarih.set("15.11.2026")
    s4 = a.formuKaydet()
    satirlar = tablo_satirlari(a)
    gozlem("4. adım: Kaydet sonucu {}; tablo: {}".format(s4, satirlar))
    ekran_al(a, "kaydedildi")
    tarih_hatasi = "Tarih GG.AA.YYYY biçiminde geçerli bir tarih olmalıdır"
    tutar_hatasi = "Tutar 0'dan büyük bir sayı olmalıdır"
    # Bütün adımların sonucu ayrı ayrı toplanır; kalırsa hangi beklentinin tutmadığı birlikte görünür.
    sorunlar = []
    if not (s2 is False and t2 == tutar_hatasi):
        sorunlar.append("2. adım tutar hatası")
    if d2 != tarih_hatasi:
        sorunlar.append("2. adım tarih hatası gösterilmedi")
    if k2 != (True, True):
        sorunlar.append("2. adım kırmızı çerçeve {}".format(k2))
    if not (s3 is False and t3 == "" and d3 == tarih_hatasi):
        sorunlar.append("3. adım mesajlar")
    if k3 != (False, True):
        sorunlar.append("3. adım kırmızı çerçeve {}".format(k3))
    if not (s4 is True and len(satirlar) == 1 and satirlar[0][4] == "15,00"):
        sorunlar.append("4. adım kayıt")
    assert sorunlar == []
    assert a.kullanici.islemler[0].tutar == Decimal("15.00")


def test_TD61_10000_kayitta_hiz(kullanici_kur, veri_yolu, gozlem):
    y = kullanici_kur()
    aylar = [(2025, 12)] + [(2026, m) for m in range(1, 12)]
    for n in range(10000):
        yil, ay = aylar[n % 12]
        y.kullanici.islemler.append(Islem(y.kullanici.yeniKimlik(), GIDER if n % 3 else GELIR,
                                          Decimal("10.00") + n % 50, "Market" if n % 2 else "Kafe",
                                          date(yil, ay, 1 + n % 28), "kayıt {}".format(n)))
    y.depo.kaydet()
    depo2 = VeriDeposu(veri_yolu)
    depo2.yukle()
    k = depo2.kullaniciBul("ayse@ornek.com")
    islem, butce = IslemYonetici(depo2, k), ButceYonetici(depo2, k)
    gozlem("Dosyadan yüklenen işlem sayısı: {}".format(len(k.islemler)))
    t0 = time.perf_counter()
    islem.islemEkle(GIDER, "450,00", "Market", "29.11.2026")
    ekleme = time.perf_counter() - t0
    t0 = time.perf_counter()
    liste = islem.islemleriListele()
    listeleme = time.perf_counter() - t0
    t0 = time.perf_counter()
    butce.aylikOzet("2026-11")
    ozet = time.perf_counter() - t0
    gozlem("islemEkle (kaydet dahil): {:.3f} sn".format(ekleme))
    gozlem("islemleriListele: {:.3f} sn, {} işlem döndü".format(listeleme, len(liste)))
    gozlem("aylikOzet('2026-11'): {:.3f} sn".format(ozet))
    assert ekleme < 1.0
    assert listeleme < 1.0
    assert ozet < 1.0
    assert len(liste) == 10001


def test_TD62_sifre_gizliligi_ve_kullanici_ayrimi(depo, veri_yolu, uygulama, gozlem, ekran_al):
    ayse = kullanici_ekle(depo, "ayse", "ayse@ornek.com", "butce2026")
    ayse.islem.islemEkle(GIDER, "450,00", "Market", "15.11.2026", "Haftalık alışveriş")
    kullanici_ekle(depo, "ali", "ali@ornek.com", "abc12345")
    with open(veri_yolu, encoding="utf-8") as f:
        metin = f.read()
    veri = json.loads(metin)
    ozetler = [(k["sifreOzeti"], k["tuz"]) for k in veri["kullanicilar"]]
    gozlem("veri.json'da 'butce2026' geçiyor mu: {}; 'abc12345' geçiyor mu: {}".format(
        "butce2026" in metin, "abc12345" in metin))
    gozlem("Kullanıcı başına özet/tuz uzunlukları: {}".format([(len(o), len(t)) for o, t in ozetler]))
    a = uygulama()
    assert arayuz_giris(a, "ali@ornek.com", "abc12345") is True
    a.ekranGoster("Ana Sayfa")
    ana = ekran_yazilari(a)
    a.ekranGoster("İşlemler")
    bos = a.bosListeMetni.get()
    satirlar = tablo_satirlari(a)
    islemler_yazi = ekran_yazilari(a)
    ekran_al(a, "ali_islemler")
    a.ekranGoster("Raporlar")
    rapor = a.raporOzetMetni
    rapor_yazi = ekran_yazilari(a)
    a.ekranGoster("Tasarruf Hedefleri")
    hedef_yazi = ekran_yazilari(a)
    gozlem("ali İşlemler: '{}', tablo {} satır".format(bos, len(satirlar)))
    gozlem("ali Raporlar (Kasım): {}".format(rapor))
    gozlem("ali Tasarruf Hedefleri ekranında hedef var mı: {}".format(
        "hayır" if yazi_var(a, "Henüz tasarruf hedefiniz yok") else "evet"))
    sizan = [y for y in ana + islemler_yazi + rapor_yazi + hedef_yazi if "450,00" in y]
    gozlem("ali'nin ekranlarında '450,00' içeren yazılar: {}".format(sizan))
    assert "butce2026" not in metin and "abc12345" not in metin
    duz = {hashlib.sha256(p.encode()).hexdigest() for p in ("butce2026", "abc12345")}
    assert all(o not in duz for o, _ in ozetler)
    assert all(re.fullmatch(r"[0-9a-f]{64}", o) and re.fullmatch(r"[0-9a-f]{32}", t) for o, t in ozetler)
    assert bos == "Henüz kayıtlı işleminiz yok" and satirlar == []
    assert "450,00" not in rapor
    assert sizan == []
