# TD-01 .. TD-31 test durumlarının pytest karşılığı (test_durumlari.json).
# Beklentiler JSON'daki "beklenen" alanından gelir; gözlemler gozlem() ile kaydedilir.

from datetime import date
from decimal import Decimal

import pytest

from conftest import (Yoneticiler, _tum_bilesenler, alan_bul, alan_kirmizi_mi, arayuz_giris, arayuz_islem_ekle,
                      arayuz_kayit, ekran_yazilari, tablo_satirlari)
from budget_tracker.arayuz import KIRMIZI, YESIL
from budget_tracker.model import tl_bicimle
from budget_tracker.veri_deposu import VeriDeposu
from budget_tracker.yoneticiler import GirdiHatasi, KullaniciYonetici

BUGUN = date(2026, 11, 29)
EPOSTA = "ayse@ornek.com"
SIFRE = "butce2026"


def d(g, a, y):
    return date(y, a, g)


# Çağrıyı yapar; (sonuç, hata_mesajı) döndürür. Beklenmeyen istisna "BEKLENMEYEN ..." olarak döner.
def dene(f, *args):
    try:
        return f(*args), None
    except GirdiHatasi as h:
        return None, h.mesaj
    except Exception as e:  # noqa: BLE001
        return None, "BEKLENMEYEN {!r}".format(e)


# Sistem testleri için: veri dosyasına kullanıcıyı ve işlemleri yazar (uygulama açılmadan önce).
# islemler: (tur, tutar, kategori, tarih) listesi.
def hazirla(veri_yolu, islemler=(), hedef=None):
    dp = VeriDeposu(veri_yolu)
    dp.yukle()
    ky = KullaniciYonetici(dp)
    ky.kayitOl("ayse", EPOSTA, SIFRE)
    y = Yoneticiler(dp, ky.girisYap(EPOSTA, SIFRE, BUGUN))
    for tur, tutar, kat, tarih in islemler:
        y.islem.islemEkle(tur, tutar, kat, tarih, "")
    if hedef:
        h = y.hedef.hedefOlustur(hedef[0], hedef[1])
        y.hedef.hedefeParaAyir(h, hedef[2])
    return y


def giris(a):
    return arayuz_giris(a, EPOSTA, SIFRE)


def bakiye_metni(a):
    a.ekranGoster("Ana Sayfa")
    return a.bakiyeMetni


def satir_sec(a, tutar, kategori):
    for iid in a.tablo.get_children():
        v = a.tablo.item(iid, "values")
        if v[2] == kategori and v[4] == tutar:
            a.tablo.selection_set(iid)
            return iid
    return None


def kategori_listesi(a):
    kutu = alan_bul(a.form, a.formKategori)
    return list(a.pencere.tk.splitlist(kutu.cget("values")))


# ---------------- UC1 / UC2 / UC3 ----------------

def test_TD01_gecerli_kayit(uygulama, gozlem, ekran_al):
    a = uygulama()
    a.sekmeler.select(1)
    sekme_once = a.sekmeler.index(a.sekmeler.select())
    gozlem("Kayıttan önce açık sekme: {} ({})".format(sekme_once, a.sekmeler.tab(sekme_once, "text")))
    sonuc = arayuz_kayit(a, "ayse", EPOSTA, SIFRE)
    sekme = a.sekmeler.index(a.sekmeler.select())
    gozlem("Kayıt sonucu: {}; kayıt hata etiketi: '{}'; açık sekme: {} ({})".format(
        sonuc, a.kayitHata.get(), sekme, a.sekmeler.tab(sekme, "text")))
    ekran_al(a, "kayit_sonrasi")
    giris_sonuc = giris(a)
    a.ekranGoster("İşlemler")
    a.formuAc()
    kategoriler = kategori_listesi(a)
    gozlem("Girişten sonra ekran: {}; kategori listesi ({}): {}".format(a.aktifEkran, len(kategoriler),
                                                                      ", ".join(kategoriler)))
    ekran_al(a, "kategori_listesi")
    assert sonuc is True and a.kayitHata.get() == ""
    assert sekme_once == 1 and sekme == 0
    assert giris_sonuc is True
    assert kategoriler == ["Market", "Kafe", "Ulaşım", "Kira", "Faturalar", "Eğlence", "Burs", "Maaş"]


def test_TD02_sifre_siniri(depo, gozlem):
    ky = KullaniciYonetici(depo)
    _, h7 = dene(ky.kayitOl, "ali", "ali@ornek.com", "abc1234")
    kayit7 = depo.kullaniciBul("ali@ornek.com")
    gozlem("7 karakter: hata '{}'; depoda kullanıcı: {}".format(h7, kayit7 is not None))
    s8, h8 = dene(ky.kayitOl, "ali", "ali@ornek.com", "abc12345")
    kayit8 = depo.kullaniciBul("ali@ornek.com")
    gozlem("8 karakter: sonuç {}, hata {}; depoda kullanıcı: {}".format(s8, h8, kayit8 is not None))
    assert h7 == "Şifre en az 8 karakter olmalıdır"
    assert kayit7 is None
    assert h8 is None and kayit8 is not None


def test_TD03_ayni_eposta(uygulama, veri_yolu, gozlem, ekran_al):
    hazirla(veri_yolu)
    a = uygulama()
    sonuc = arayuz_kayit(a, "ayse2", "AYSE@ornek.com", "yenisifre1")
    hesaplar = [k for k in a.depo.kullanicilar if k.eposta.lower() == EPOSTA]
    gozlem("Kayıt sonucu: {}; kayıt hata etiketi: '{}'; bu e-postaya ait hesap sayısı: {}".format(
        sonuc, a.kayitHata.get(), len(hesaplar)))
    ekran_al(a, "hata")
    assert sonuc is False
    assert a.kayitHata.get() == "Bu e-posta adresiyle kayıtlı bir hesap var"
    assert len(hesaplar) == 1


def test_TD04_gecersiz_eposta_bos_ad(depo, gozlem):
    ky = KullaniciYonetici(depo)
    _, h1 = dene(ky.kayitOl, "ayse", "ayseornek.com", SIFRE)
    gozlem("Geçersiz e-posta: hata '{}'; kullanıcı sayısı: {}".format(h1, len(depo.kullanicilar)))
    _, h2 = dene(ky.kayitOl, "", EPOSTA, SIFRE)
    gozlem("Boş kullanıcı adı: hata '{}'; kullanıcı sayısı: {}".format(h2, len(depo.kullanicilar)))
    assert h1 == "Geçerli bir e-posta adresi girin"
    assert h2 == "Kullanıcı adı boş bırakılamaz"
    assert len(depo.kullanicilar) == 0


def test_TD05_dogru_giris(uygulama, veri_yolu, gozlem, ekran_al):
    hazirla(veri_yolu, [("GELIR", "5000", "Burs", d(1, 11, 2026)), ("GIDER", "450", "Market", d(15, 11, 2026))])
    a = uygulama()
    sonuc = giris(a)
    gozlem("Giriş sonucu: {}; açık ekran: {}; karşılama: '{}'; bakiye: '{}'".format(
        sonuc, a.aktifEkran, a.hosgeldinMetni, a.bakiyeMetni))
    ekran_al(a, "ana_sayfa")
    yazilar = ekran_yazilari(a)
    assert sonuc is True and a.aktifEkran == "Ana Sayfa"
    assert "Merhaba, ayse" in yazilar
    assert "Güncel bakiye: 4.550,00 TL" in yazilar


def test_TD06_yanlis_sifre(uygulama, veri_yolu, gozlem, ekran_al):
    hazirla(veri_yolu)
    a = uygulama()
    sonuc = arayuz_giris(a, EPOSTA, "yanlis123")
    gozlem("Giriş sonucu: {}; açık ekran: {}; giriş hata etiketi: '{}'; kayıt hata etiketi: '{}'".format(
        sonuc, a.aktifEkran, a.girisHata.get(), a.kayitHata.get()))
    ekran_al(a, "hata")
    assert sonuc is False and a.aktifEkran == "Giriş"
    assert a.girisHata.get() == "E-posta veya şifre hatalı"
    assert a.kayitHata.get() == ""


def test_TD07_kayitsiz_eposta(depo, gozlem):
    ky = KullaniciYonetici(depo)
    ky.kayitOl("ayse", EPOSTA, SIFRE)
    s, h = dene(ky.girisYap, "yok@ornek.com", SIFRE, BUGUN)
    _, h_yanlis = dene(ky.girisYap, EPOSTA, "yanlis123", BUGUN)
    gozlem("Kayıtsız e-posta: sonuç {}, hata '{}'; yanlış şifre hatası: '{}'".format(s, h, h_yanlis))
    assert s is None and h == "E-posta veya şifre hatalı"
    assert h == h_yanlis


def test_TD08_eposta_buyuk_kucuk(depo, gozlem):
    ky = KullaniciYonetici(depo)
    ky.kayitOl("ayse", EPOSTA, SIFRE)
    k, h = dene(ky.girisYap, "Ayse@Ornek.COM", SIFRE, BUGUN)
    gozlem("Giriş hatası: {}; dönen kullanıcı: {}; güncel bakiye: {} TL".format(
        h, k.eposta if k else None, tl_bicimle(k.guncelBakiyeHesapla()) if k else None))
    assert h is None and k is not None
    assert k.eposta == EPOSTA
    assert k.guncelBakiyeHesapla() == Decimal("0.00")


def test_TD09_cikis_giris_ekrani(uygulama, veri_yolu, gozlem, ekran_al):
    hazirla(veri_yolu)
    a = uygulama()
    giris(a)
    ekran_al(a, "once")
    a.cikisYap()
    yazilar = ekran_yazilari(a)
    menu = [y for y in yazilar if y.strip() in ("Ana Sayfa", "İşlemler", "Bütçe Limitleri", "Çıkış Yap")]
    gozlem("Açık ekran: {}; aktif kullanıcı: {}; ekranda 'Merhaba'/'Güncel bakiye' yazısı: {}; menü yazıları: {}".format(
        a.aktifEkran, a.kullanici, any(y.startswith(("Merhaba", "Güncel bakiye")) for y in yazilar), menu))
    ekran_al(a, "sonra")
    assert a.aktifEkran == "Giriş" and a.kullanici is None
    assert not any(y.startswith(("Merhaba", "Güncel bakiye")) for y in yazilar)
    assert menu == []


def test_TD10_cikis_sonrasi_veri(depo, veri_yolu, gozlem):
    ky = KullaniciYonetici(depo)
    ky.kayitOl("ayse", EPOSTA, SIFRE)
    k1 = ky.girisYap(EPOSTA, SIFRE, BUGUN)
    y = Yoneticiler(depo, k1)
    y.islem.islemEkle("GELIR", "5000", "Burs", d(1, 11, 2026))
    y.islem.islemEkle("GIDER", "450", "Market", d(15, 11, 2026))
    once = (k1.guncelBakiyeHesapla(), len(k1.islemler))
    ky.cikisYap()
    cikis_sonrasi = ky.aktifKullanici
    gozlem("Çıkıştan sonra aktif kullanıcı: {}".format(cikis_sonrasi))
    k2, h = dene(ky.girisYap, EPOSTA, SIFRE, BUGUN)
    gozlem("Yeniden giriş hatası: {}; kullanıcı: {}; bakiye: {} TL; işlem sayısı: {}".format(
        h, k2.eposta if k2 else None, tl_bicimle(k2.guncelBakiyeHesapla()) if k2 else None,
        len(k2.islemler) if k2 else None))
    yeni = VeriDeposu(veri_yolu)
    yeni.yukle()
    kd = yeni.kullaniciBul(EPOSTA)
    gozlem("Dosyadan yeniden yüklenen bakiye: {} TL".format(tl_bicimle(kd.guncelBakiyeHesapla())))
    assert cikis_sonrasi is None
    assert ky.aktifKullanici is k2
    assert h is None and k2.eposta == EPOSTA
    assert k2.guncelBakiyeHesapla() == Decimal("4550.00") == once[0]
    assert len(k2.islemler) == once[1] == 2


# ---------------- UC4 - UC6: işlemler ----------------

def test_TD11_gecerli_gider(uygulama, veri_yolu, gozlem, ekran_al):
    hazirla(veri_yolu, [("GELIR", "5000", "Burs", d(1, 11, 2026))])
    a = uygulama()
    giris(a)
    onceki = bakiye_metni(a)
    a._yeniIslemAc()
    a.formTur.set("GIDER")
    a.formTutar.set("450")
    a.formKategori.set("Market")
    a.formTarih.set("15.11.2026")
    a.formAciklama.set("")
    sonuc = a.formuKaydet()
    hatalar = (a.formTutarHata.get(), a.formKategoriHata.get(), a.formTarihHata.get()) if hasattr(
        a, "formTutarHata") else ()
    a.ekranGoster("İşlemler")
    satirlar = tablo_satirlari(a)
    iid = a.tablo.get_children()[0] if satirlar else None
    etiketler = a.tablo.item(iid, "tags") if iid else ()
    renk = a.tablo.tag_configure("gider", "foreground") if iid else None
    gozlem("Önceki bakiye: '{}'; kaydet sonucu: {}".format(onceki, sonuc))
    gozlem("Tabloda {} satır: {}; satır etiketi {}, yazı rengi {}".format(
        len(satirlar), "; ".join(" ".join(s) for s in satirlar), list(etiketler), renk))
    sonraki = bakiye_metni(a)
    gozlem("Sonraki bakiye: '{}'".format(sonraki))
    a.ekranGoster("İşlemler")
    ekran_al(a, "tablo")
    assert sonuc is True
    assert ("15.11.2026", "Gider", "Market", "", "450,00") in satirlar
    assert "gider" in etiketler and str(renk) == KIRMIZI
    assert sonraki == "Güncel bakiye: 4.550,00 TL"


def test_TD12_sayi_olmayan_bos_tutar(uygulama, veri_yolu, gozlem, ekran_al):
    hazirla(veri_yolu)
    a = uygulama()
    giris(a)
    a.ekranGoster("İşlemler")
    a.formuAc()
    onceki = a.kullanici.guncelBakiyeHesapla()
    sonuclar = []
    for ad, tutar in (("abc", "abc"), ("bos", "")):
        a.formTur.set("GIDER")
        a.formTutar.set(tutar)
        a.formKategori.set("Market")
        s = a.formuKaydet()
        alan = alan_bul(a.form, a.formTutar)
        kirmizi = alan_kirmizi_mi(alan) if alan is not None else None
        sonuclar.append((s, a.formTutarHata.get(), kirmizi))
        gozlem("Tutar '{}': kaydet sonucu {}; hata etiketi '{}'; Tutar alanı kırmızı çerçeveli: {}".format(
            tutar, s, a.formTutarHata.get(), kirmizi))
        ekran_al(a, ad)
    sonraki = a.kullanici.guncelBakiyeHesapla()
    satirlar = tablo_satirlari(a)
    gozlem("Tabloda {} satır; bakiye {} -> {} TL; pencere açık: {}".format(
        len(satirlar), tl_bicimle(onceki), tl_bicimle(sonraki), bool(a.pencere.winfo_exists())))
    for s, hata, kirmizi in sonuclar:
        assert s is False
        assert hata == "Tutar 0'dan büyük bir sayı olmalıdır"
        assert kirmizi is True
    assert satirlar == [] and sonraki == onceki


def test_TD13_tutar_alt_siniri(kullanici_kur, gozlem):
    y = kullanici_kur()
    sonuc = {}
    for tutar in ("0,00", "-50", "0,01"):
        i, h = dene(y.islem.islemEkle, "GIDER", tutar, "Market", "15.11.2026", "")
        sonuc[tutar] = (i, h)
        gozlem("Tutar '{}': hata '{}'; eklenen tutar: {}; toplam işlem: {}".format(
            tutar, h, i.tutar if i else None, len(y.kullanici.islemler)))
    for tutar in ("0,00", "-50"):
        assert sonuc[tutar][0] is None and sonuc[tutar][1] == "Tutar 0'dan büyük bir sayı olmalıdır"
    assert sonuc["0,01"][1] is None and sonuc["0,01"][0].tutar == Decimal("0.01")
    assert len(y.kullanici.islemler) == 1


def test_TD14_yuvarlama_ayiricilar(kullanici_kur, gozlem):
    y = kullanici_kur()
    kaydedilen = []
    for tutar in ("12,5", "12.5", "12,345", "1.000,00"):
        i, h = dene(y.islem.islemEkle, "GIDER", tutar, "Market", "15.11.2026", "")
        kaydedilen.append(i.tutar if i else h)
        gozlem("Tutar '{}': kaydedilen {}".format(tutar, i.tutar if i else "hata: " + str(h)))
    assert kaydedilen == [Decimal("12.50"), Decimal("12.50"), Decimal("12.35"), Decimal("1000.00")]


def test_TD15_tarih_dogrulama(kullanici_kur, gozlem):
    y = kullanici_kur()
    sonuc = []
    for tarih in ("31.02.2026", "29.02.2026", "abc", "29.02.2028"):
        i, h = dene(y.islem.islemEkle, "GIDER", "100", "Kafe", tarih, "")
        sonuc.append((tarih, i, h))
        gozlem("Tarih '{}': hata '{}'; işlem: {}; toplam işlem: {}".format(
            tarih, h, i.tarih.strftime("%d.%m.%Y") if i else None, len(y.kullanici.islemler)))
    for tarih, i, h in sonuc[:3]:
        assert i is None and h == "Tarih GG.AA.YYYY biçiminde geçerli bir tarih olmalıdır"
    assert sonuc[3][2] is None and sonuc[3][1].tarih == date(2028, 2, 29)
    assert len(y.kullanici.islemler) == 1


def test_TD16_bakiyeden_buyuk_gider(uygulama, veri_yolu, gozlem, ekran_al):
    hazirla(veri_yolu, [("GELIR", "100", "Burs", d(1, 11, 2026))])
    a = uygulama()
    giris(a)
    onceki = bakiye_metni(a)
    a._yeniIslemAc()
    a.formTur.set("GIDER")
    a.formTutar.set("150,00")
    a.formKategori.set("Kira")
    a.formTarih.set("01.11.2026")
    sonuc = a.formuKaydet()
    gozlem("Önceki bakiye: '{}'; kaydet sonucu: {}; hata etiketleri: '{}' '{}' '{}'".format(
        onceki, sonuc, a.formTutarHata.get(), a.formKategoriHata.get(), a.formTarihHata.get()))
    sonraki = bakiye_metni(a)
    gozlem("Sonraki bakiye: '{}'".format(sonraki))
    ekran_al(a, "bakiye")
    assert sonuc is True
    assert sonraki == "Güncel bakiye: -50,00 TL"


def test_TD17_tutar_duzenleme(uygulama, veri_yolu, gozlem, ekran_al):
    hazirla(veri_yolu, [("GELIR", "5000", "Burs", d(1, 11, 2026)), ("GIDER", "450", "Market", d(15, 11, 2026))])
    a = uygulama()
    giris(a)
    onceki = a.kullanici.guncelBakiyeHesapla()
    a.ekranGoster("İşlemler")
    iid = satir_sec(a, "450,00", "Market")
    a.duzenlemeyiAc()
    a.formTutar.set("500,00")
    sonuc = a.formuKaydet()
    satirlar = tablo_satirlari(a)
    gozlem("Düzenleme sonucu: {}; hata: '{}'; tablo: {}".format(
        sonuc, a.formTutarHata.get(), "; ".join(" ".join(s) for s in satirlar)))
    ekran_al(a, "tablo")
    a.anaAy.set("Kasım 2026")
    a.ekranGoster("Ana Sayfa")
    yazilar = ekran_yazilari(a)
    ozet = a.anaOzet
    sonraki = a.kullanici.guncelBakiyeHesapla()
    gozlem("Ana Sayfa özeti: gelir {}, gider {}, kalan {} TL; bakiye {} -> {} TL".format(
        tl_bicimle(ozet["gelir"]), tl_bicimle(ozet["gider"]), tl_bicimle(ozet["kalan"]),
        tl_bicimle(onceki), tl_bicimle(sonraki)))
    ekran_al(a, "ozet")
    assert iid is not None and sonuc is True
    assert ("15.11.2026", "Gider", "Market", "", "500,00") in satirlar
    assert ozet["gider"] == Decimal("500.00") and ozet["kalan"] == Decimal("4500.00")
    assert "500,00 TL" in yazilar and "4.500,00 TL" in yazilar
    assert onceki - sonraki == Decimal("50.00")


def test_TD18_gecersiz_duzenleme(kullanici_kur, gozlem):
    y = kullanici_kur()
    islem = y.islem.islemEkle("GIDER", "450", "Market", "15.11.2026", "")
    _, h1 = dene(y.islem.islemDuzenle, islem, "-10", "Market", "15.11.2026")
    _, h2 = dene(y.islem.islemDuzenle, islem, "450", "Market", "32.11.2026")
    gozlem("Tutar -10: hata '{}'; tarih 32.11.2026: hata '{}'".format(h1, h2))
    gozlem("İşlem şimdi: {} TL, {}".format(tl_bicimle(islem.tutar), islem.tarih.strftime("%d.%m.%Y")))
    assert h1 == "Tutar 0'dan büyük bir sayı olmalıdır"
    assert h2 == "Tarih GG.AA.YYYY biçiminde geçerli bir tarih olmalıdır"
    assert islem.tutar == Decimal("450.00") and islem.tarih == date(2026, 11, 15)


def test_TD19_onayla_silme(uygulama, veri_yolu, gozlem, ekran_al):
    hazirla(veri_yolu, [("GELIR", "5000", "Burs", d(1, 11, 2026)), ("GIDER", "450", "Market", d(15, 11, 2026))])
    a = uygulama()
    giris(a)
    onceki = bakiye_metni(a)
    a.ekranGoster("İşlemler")
    satir_sec(a, "450,00", "Market")
    sorular = []
    a.onayIste = lambda m: (sorular.append(m), True)[1]
    sonuc = a.seciliyiSil()
    satirlar = tablo_satirlari(a)
    gozlem("Sorulan: {}; silme sonucu: {}; tablo: {}".format(
        sorular, sonuc, "; ".join(" ".join(s) for s in satirlar)))
    ekran_al(a, "tablo")
    sonraki = bakiye_metni(a)
    gozlem("Bakiye: '{}' -> '{}'".format(onceki, sonraki))
    assert sorular == ["Bu işlemi silmek istiyor musunuz?"]
    assert sonuc is True
    assert not any(s[2] == "Market" for s in satirlar)
    assert sonraki == "Güncel bakiye: 5.000,00 TL"


def test_TD20_silmekten_vazgecme(uygulama, veri_yolu, gozlem, ekran_al):
    hazirla(veri_yolu, [("GELIR", "5000", "Burs", d(1, 11, 2026)), ("GIDER", "450", "Market", d(15, 11, 2026))])
    a = uygulama()
    giris(a)
    onceki = bakiye_metni(a)
    a.ekranGoster("İşlemler")
    secilen = satir_sec(a, "450,00", "Market")
    sorular = []
    a.onayIste = lambda m: (sorular.append(m), False)[1]
    sonuc = a.seciliyiSil()
    satirlar = tablo_satirlari(a)
    gozlem("Sorulan: {}; silme sonucu: {}; tablo: {}".format(
        sorular, sonuc, "; ".join(" ".join(s) for s in satirlar)))
    ekran_al(a, "tablo")
    sonraki = bakiye_metni(a)
    gozlem("Bakiye: '{}' -> '{}'".format(onceki, sonraki))
    a.ekranGoster("İşlemler")
    assert secilen is not None
    assert sorular == ["Bu işlemi silmek istiyor musunuz?"]
    assert sonuc is False
    assert any(s[2] == "Market" and s[4] == "450,00" for s in tablo_satirlari(a))
    assert sonraki == onceki


def test_TD21_tarih_sirasi(kullanici_kur, gozlem):
    y = kullanici_kur()
    for t in ("10.11.2026", "02.11.2026", "25.11.2026"):
        y.islem.islemEkle("GIDER", "100", "Market", t, "")
    sira = [i.tarih.strftime("%d.%m.%Y") for i in y.islem.islemleriListele()]
    gozlem("Liste sırası: {}".format(", ".join(sira)))
    assert sira == ["25.11.2026", "10.11.2026", "02.11.2026"]


def test_TD22_kategori_ay_filtresi(uygulama, veri_yolu, gozlem, ekran_al):
    hazirla(veri_yolu, [("GIDER", "300", "Market", d(15, 10, 2026)), ("GIDER", "450", "Market", d(15, 11, 2026)),
                        ("GIDER", "80", "Kafe", d(16, 11, 2026))])
    a = uygulama()
    giris(a)
    a.ekranGoster("İşlemler")
    adimlar = []
    for kat, ay, ad in (("Market", "Tümü", "market"), ("Market", "Kasım 2026", "market_kasim"),
                        ("Tümü", "Kasım 2026", "kasim"), ("Tümü", "Tümü", "tumu")):
        a.filtreKategori.set(kat)
        a.filtreAy.set(ay)
        a.listeyiYenile()
        tutarlar = [s[4] for s in tablo_satirlari(a)]
        adimlar.append(tutarlar)
        gozlem("Kategori {}, ay {}: tabloda {}".format(kat, ay, ", ".join(tutarlar) or "satır yok"))
        ekran_al(a, ad)
    assert adimlar[0] == ["450,00", "300,00"]
    assert adimlar[1] == ["450,00"]
    assert adimlar[2] == ["80,00", "450,00"]
    assert adimlar[3] == ["80,00", "450,00", "300,00"]


def test_TD23_bos_liste_mesaji(uygulama, gozlem, ekran_al):
    a = uygulama()
    arayuz_kayit(a, "ayse", EPOSTA, SIFRE)
    giris(a)
    a.ekranGoster("İşlemler")
    satirlar = tablo_satirlari(a)
    gozlem("Tablo satır sayısı: {}; boş liste mesajı: '{}'".format(len(satirlar), a.bosListeMetni.get()))
    ekran_al(a, "bos")
    assert satirlar == []
    assert a.bosListeMetni.get() == "Henüz kayıtlı işleminiz yok"


# ---------------- UC7: kategori ----------------

def test_TD24_yeni_kategori(uygulama, veri_yolu, gozlem, ekran_al):
    hazirla(veri_yolu)
    a = uygulama()
    giris(a)
    a.ekranGoster("Bütçe Limitleri")
    a.yeniKategori.set("  Kitap  ")
    sonuc = a.kategoriEkle()
    eklenen = [k for k in a.kullanici.kategoriler if k.kullaniciTanimli]
    limit_alani = a.limitAlanlari.get("Kitap")
    giris_kutusu = alan_bul(a.icerik, limit_alani) if limit_alani is not None else None
    gozlem("Ekleme sonucu: {}; hata: '{}'; kullanıcı kategorileri: {}; limit satırı ve alanı: {}".format(
        sonuc, a.kategoriHata.get(), [repr(k.ad) for k in eklenen], giris_kutusu is not None))
    ekran_al(a, "limitler")
    a.ekranGoster("İşlemler")
    a.formuAc()
    liste = kategori_listesi(a)
    gozlem("Yeni İşlem kategori listesi: {}".format(", ".join(liste)))
    assert sonuc is True
    assert [k.ad for k in eklenen] == ["Kitap"]
    assert giris_kutusu is not None
    assert "Kitap" in liste


def test_TD25_ayni_adda_kategori(kullanici_kur, gozlem):
    y = kullanici_kur()
    y.butce.kategoriEkle("İnternet")
    onceki = len(y.kullanici.kategoriler)
    hatalar = []
    for ad in ("MARKET", " market ", "internet"):
        k, h = dene(y.butce.kategoriEkle, ad)
        hatalar.append((k, h))
        gozlem("'{}': hata '{}'; kategori sayısı: {}".format(ad, h, len(y.kullanici.kategoriler)))
    for k, h in hatalar:
        assert k is None and h == "Bu adda bir kategori zaten var"
    assert len(y.kullanici.kategoriler) == onceki


def test_TD26_bos_kategori_adi(kullanici_kur, gozlem):
    y = kullanici_kur()
    onceki = len(y.kullanici.kategoriler)
    hatalar = []
    for ad in ("", "   "):
        k, h = dene(y.butce.kategoriEkle, ad)
        hatalar.append((k, h))
        gozlem("'{}': hata '{}'; kategori sayısı: {}".format(ad, h, len(y.kullanici.kategoriler)))
    for k, h in hatalar:
        assert k is None and h == "Kategori adı boş bırakılamaz"
    assert len(y.kullanici.kategoriler) == onceki


# ---------------- UC8: limitler ----------------

def test_TD27_aylik_limit(uygulama, veri_yolu, gozlem, ekran_al):
    hazirla(veri_yolu, [("GIDER", "450", "Market", d(15, 11, 2026))])
    a = uygulama()
    giris(a)
    a.ekranGoster("Bütçe Limitleri")
    a.limitAy.set("Kasım 2026")
    a.ekranGoster("Bütçe Limitleri")
    a.limitAlanlari["Market"].set("1.000,00")
    sonuc = a.limitleriKaydet()
    tuval = [w for w in _tum_bilesenler(a.icerik) if w.winfo_class() == "Canvas"][0]
    dikdortgenler = tuval.find_all()
    renk = tuval.itemcget(dikdortgenler[0], "fill") if dikdortgenler else None
    genislik = tuval.coords(dikdortgenler[0])[2] if dikdortgenler else None
    yazilar = ekran_yazilari(a)
    kayitli = [l for l in a.kullanici.limitler if l.kategori == "Market" and l.ay == "2026-11"]
    gozlem("Kaydet sonucu: {}; kayıtlı limit: {}; limit alanı: '{}'; çubuk rengi: {}, dolu genişlik: {}/180; "
           "harcama yazısı var: {}; durum yazısı: '{}'".format(
               sonuc, [tl_bicimle(l.limitTutari) for l in kayitli], a.limitAlanlari["Market"].get(), renk,
               genislik, "450,00 TL" in yazilar, a.limitDurumYazilari["Market"]))
    ekran_al(a, "limitler")
    a.ekranGoster("Ana Sayfa")
    gozlem("Ana Sayfa uyarıları: {}; durum çubuğu: '{}'".format(a.anaUyarilar, a.durumMetni.get()))
    assert sonuc is True
    assert len(kayitli) == 1 and kayitli[0].limitTutari == Decimal("1000.00")
    assert renk == YESIL
    assert a.limitAlanlari["Market"].get() == "1.000,00"
    assert genislik is not None and abs(genislik - 81.0) < 0.01
    assert "450,00 TL" in yazilar
    assert a.limitDurumYazilari["Market"] == "Normal"
    assert a.anaUyarilar == []


def test_TD28_sifir_negatif_bos_limit(kullanici_kur, gozlem):
    y = kullanici_kur()
    y.butce.limitBelirle("Kafe", "2026-11", "500")
    _, h0 = dene(y.butce.limitBelirle, "Market", "2026-11", "0")
    _, h1 = dene(y.butce.limitBelirle, "Market", "2026-11", "-100")
    market_limit = [l for l in y.kullanici.limitler if l.kategori == "Market"]
    gozlem("Limit '0': hata '{}'; limit '-100': hata '{}'; Market limit kaydı sayısı: {}".format(
        h0, h1, len(market_limit)))
    _, h2 = dene(y.butce.limitBelirle, "Kafe", "2026-11", "")
    kafe_limit = [l for l in y.kullanici.limitler if l.kategori == "Kafe" and l.ay == "2026-11"]
    y.islem.islemEkle("GIDER", "450", "Kafe", "15.11.2026", "")
    seviye = y.butce.limitKontrolEt("Kafe", "2026-11")
    gozlem("Boş limit: hata {}; Kafe 2026-11 limit kaydı sayısı: {}; 450,00 TL Kafe gideri sonrası seviye: {}".format(
        h2, len(kafe_limit), seviye[0]))
    assert h0 is not None and h1 is not None
    assert not str(h0).startswith("BEKLENMEYEN") and not str(h1).startswith("BEKLENMEYEN")
    assert market_limit == []
    assert h2 is None and kafe_limit == []
    assert seviye[0] == "YOK"


def test_TD29_limit_ay_bazinda(kullanici_kur, gozlem):
    y = kullanici_kur()
    y.butce.limitBelirle("Market", "2026-11", "1000")
    y.islem.islemEkle("GIDER", "900", "Market", "15.10.2026", "")
    y.islem.islemEkle("GIDER", "100", "Market", "15.11.2026", "")
    kasim = y.butce.limitKontrolEt("Market", "2026-11")
    kasim_harcama = y.butce.kategoriHarcamasi("Market", "2026-11")
    gozlem("Kasım: harcama {} TL, seviye {}".format(tl_bicimle(kasim_harcama), kasim[0]))
    y.islem.islemEkle("GIDER", "50", "Market", "15.10.2026", "")
    ekim = y.butce.limitKontrolEt("Market", "2026-10")
    gozlem("Ekim: seviye {}, aşım {} TL".format(ekim[0], tl_bicimle(ekim[1])))
    assert kasim_harcama == Decimal("100.00") and kasim[0] == "YOK"
    assert ekim[0] == "YOK"


# ---------------- UC9 / UC12: özet ve dağılım ----------------

def test_TD30_aylik_ozet(kullanici_kur, gozlem):
    y = kullanici_kur()
    y.islem.islemEkle("GELIR", "5000", "Burs", "01.11.2026", "")
    y.islem.islemEkle("GIDER", "450", "Market", "15.11.2026", "")
    y.islem.islemEkle("GIDER", "80,50", "Kafe", "16.11.2026", "")
    y.islem.islemEkle("GIDER", "3000", "Kira", "05.10.2026", "")
    hedef = y.hedef.hedefOlustur("Laptop", "20000")
    y.hedef.hedefeParaAyir(hedef, "1000")
    ozet = y.butce.aylikOzet("2026-11")
    bakiye = y.kullanici.guncelBakiyeHesapla()
    gozlem("Özet: gelir {}, gider {}, kalan {} TL; güncel bakiye {} TL".format(
        tl_bicimle(ozet["gelir"]), tl_bicimle(ozet["gider"]), tl_bicimle(ozet["kalan"]), tl_bicimle(bakiye)))
    assert ozet["gelir"] == Decimal("5000.00")
    assert ozet["gider"] == Decimal("530.50")
    assert ozet["kalan"] == Decimal("4469.50")
    assert bakiye == Decimal("469.50")


def test_TD31_dagilim_yuzde_100(kullanici_kur, gozlem):
    y = kullanici_kur()
    y.islem.islemEkle("GELIR", "5000", "Burs", "01.11.2026", "")
    for kat in ("Market", "Kafe", "Ulaşım"):
        y.islem.islemEkle("GIDER", "100", kat, "10.11.2026", "")
    dagilim = y.butce.kategoriDagilimi("2026-11")
    yuzdeler = {k: v[1] for k, v in dagilim.items()}
    toplam = sum(yuzdeler.values())
    gozlem("Kategoriler: {}; yüzdeler: {}; toplam: {}".format(
        list(dagilim), {k: tl_bicimle(v) for k, v in yuzdeler.items()}, tl_bicimle(toplam)))
    assert set(dagilim) == {"Market", "Kafe", "Ulaşım"}
    assert sorted(yuzdeler.values()) == [Decimal("33.33"), Decimal("33.33"), Decimal("33.34")]
    assert toplam == Decimal("100.00")
