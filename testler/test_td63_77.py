# Test durumları TD-63 ... TD-77 (ek hata / sınır durumları) için pytest testleri.
# Beklentiler test_durumlari.json'daki "beklenen" alanından gelir; kod farklı davranıyorsa test kalır.

import csv
import os
from datetime import date
from decimal import Decimal

from conftest import (_tum_bilesenler, arayuz_giris, arayuz_islem_ekle, arayuz_kayit, ekran_yazilari,
                      tablo_satirlari)
from budget_tracker.arayuz import TUMU
from budget_tracker.model import GELIR, GIDER, ROZET_DISIPLINLI, ROZET_DUZENLI, ROZET_HEDEF_AVCISI, tl_bicimle
from budget_tracker.yoneticiler import (ButceYonetici, GIRIS_HATASI, GirdiHatasi, HedefYonetici, IslemYonetici,
                                        KullaniciYonetici, TUTAR_HATASI)

BUGUN = date(2026, 11, 29)


# ---------- ortak yardımcılar ----------

# Uygulamayı açar, ayse@ornek.com'u kaydedip giriş yaptırır.
def giris_yapmis(uygulama, bugun=None, eposta="ayse@ornek.com", sifre="butce2026"):
    a = uygulama(bugun)
    arayuz_kayit(a, "ayse", eposta, sifre)
    assert arayuz_giris(a, eposta, sifre) is True
    return a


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


def yazi_var(a, parca):
    return any(parca in y for y in ekran_yazilari(a))


# Raporlar ekranında ayı seçer ve ekranda görünen seçimi döndürür.
def rapor_ayi_sec(a, metin):
    a.ekranGoster("Raporlar")
    a.raporAy.set(metin)
    a.ekranGoster("Raporlar")
    return a.raporAy.get()


# Tablo satırlarını okunur metne çevirir.
def satir_metni(satirlar):
    return [" ".join(s) for s in satirlar]


# ---------- TD-63 ... TD-66 ----------

def test_TD63_butun_alanlar_bosken_kayit(uygulama, gozlem, ekran_al):
    a = uygulama()
    sonuc = arayuz_kayit(a, "", "", "")
    secili = a.sekmeler.index(a.sekmeler.select())
    mesaj = a.kayitHata.get()
    hesaplar = len(a.depo.kullanicilar)
    gozlem("kayitOl() sonucu: {}; Kayıt Ol hata etiketi: '{}'".format(sonuc, mesaj))
    gozlem("Açık sekme sırası: {} (1 = Kayıt Ol); pencere hâlâ var: {}".format(secili, bool(a.pencere.winfo_exists())))
    gozlem("Veri deposundaki hesap sayısı: {}".format(hesaplar))
    ekran_al(a, "bos_kayit")
    assert sonuc is False
    assert mesaj == "Kullanıcı adı boş bırakılamaz"
    assert secili == 1
    assert a.aktifEkran == "Giriş" and a.pencere.winfo_exists()
    assert hesaplar == 0


def test_TD64_sifrede_bir_karakter_eksik_ve_fazla(depo, gozlem):
    ky = KullaniciYonetici(depo)
    ky.kayitOl("ayse", "ayse@ornek.com", "butce2026")
    sonuclar = []
    for sifre in ("butce202", "butce20266", "butce2026"):
        k, h = dene(gozlem, "girisYap " + sifre, ky.girisYap, "ayse@ornek.com", sifre, BUGUN)
        sonuclar.append((k, h))
        gozlem("girisYap('{}'): {}".format(sifre, hata_metni(h) if h else "giriş başarılı, kullanıcı {}, bakiye {} TL".format(
            k.eposta, tl_bicimle(k.guncelBakiyeHesapla()))))
    (k1, h1), (k2, h2), (k3, h3) = sonuclar
    assert k1 is None and h1 is not None and h1.mesaj == GIRIS_HATASI
    assert k2 is None and h2 is not None and h2.mesaj == GIRIS_HATASI
    assert h3 is None and k3 is not None
    assert k3.eposta == "ayse@ornek.com"
    assert k3.guncelBakiyeHesapla() == Decimal("0.00")
    assert ky.aktifKullanici is k3


def test_TD65_bos_alanlarla_giris(uygulama, gozlem, ekran_al):
    a = uygulama()
    arayuz_kayit(a, "ayse", "ayse@ornek.com", "butce2026")
    sonuc = arayuz_giris(a, "", "")
    mesaj = a.girisHata.get()
    gozlem("girisYap() sonucu: {}; Giriş Ekranı hata etiketi: '{}'".format(sonuc, mesaj))
    gozlem("Açık ekran: {}; aktif kullanıcı: {}; pencere hâlâ var: {}".format(
        a.aktifEkran, a.kullanici, bool(a.pencere.winfo_exists())))
    ekran_al(a, "bos_giris")
    assert sonuc is False
    assert a.kullanici is None and a.aktifEkran == "Giriş"
    assert a.pencere.winfo_exists()
    assert mesaj == GIRIS_HATASI


def test_TD66_kaydedilmemis_form_acikken_cikis(uygulama, gozlem, ekran_al):
    a = giris_yapmis(uygulama)
    a.islemYonetici.islemEkle(GELIR, "5.000,00", "Burs", "01.11.2026", "Burs")
    a.islemYonetici.islemEkle(GIDER, "450,00", "Market", "15.11.2026", "Market")
    a.islemYonetici.islemEkle(GIDER, "80,00", "Kafe", "16.11.2026", "Kafe")
    a.ekranGoster("İşlemler")
    onceki_bakiye = a.kullanici.guncelBakiyeHesapla()
    a.formuAc()
    a.formTur.set(GIDER)
    a.formTutar.set("120")
    a.formKategori.set("Kafe")
    a.formTarih.set("20.11.2026")
    ekran_al(a, "kaydedilmemis_form")
    a.cikisYap()
    cikis_ekrani = a.aktifEkran
    var = bool(a.pencere.winfo_exists())
    gozlem("Çıkıştan sonra açık ekran: {}; pencere hâlâ var: {}; aktif kullanıcı: {}".format(cikis_ekrani, var, a.kullanici))
    sonuc = arayuz_giris(a, "ayse@ornek.com", "butce2026")
    a.ekranGoster("İşlemler")
    satirlar = tablo_satirlari(a)
    bakiye = a.kullanici.guncelBakiyeHesapla()
    gozlem("Yeniden giriş sonucu: {}; tabloda {} satır: {}".format(sonuc, len(satirlar), satir_metni(satirlar)))
    gozlem("Güncel bakiye: önce {} TL, sonra {} TL".format(tl_bicimle(onceki_bakiye), tl_bicimle(bakiye)))
    ekran_al(a, "yeniden_giris")
    assert cikis_ekrani == "Giriş" and var
    assert sonuc is True
    assert len(satirlar) == 3
    assert not any(s[2] == "Kafe" and s[4] == "120,00" for s in satirlar)
    assert bakiye == onceki_bakiye


# ---------- TD-67 ... TD-69 ----------

def test_TD67_kategori_ve_tarih_duzenleme(uygulama, gozlem, ekran_al):
    a = giris_yapmis(uygulama)
    a.islemYonetici.islemEkle(GELIR, "5.000,00", "Burs", "01.11.2026", "Burs")
    islem = a.islemYonetici.islemEkle(GIDER, "450,00", "Market", "15.11.2026", "Market")
    a.ekranGoster("İşlemler")
    onceki = a.kullanici.guncelBakiyeHesapla()
    a.tablo.selection_set(str(islem.kimlik))
    a.duzenlemeyiAc()
    form_acik = a.formAcik and a.duzenlenen is islem
    a.formKategori.set("Kafe")
    a.formTarih.set("15.10.2026")
    sonuc = a.formuKaydet()
    satirlar = tablo_satirlari(a)
    gozlem("Düzenleme formu açıldı: {}; formuKaydet() sonucu: {}; hata etiketleri: '{}' '{}' '{}'".format(
        form_acik, sonuc, a.formTutarHata.get(), a.formKategoriHata.get(), a.formTarihHata.get()))
    gozlem("Tabloda {} satır: {}".format(len(satirlar), satir_metni(satirlar)))
    ekran_al(a, "duzenlenmis_islem")
    ozetler = {}
    for ay_metni in ("Kasım 2026", "Ekim 2026"):
        a.ekranGoster("Ana Sayfa")
        a.anaAy.set(ay_metni)
        a.ekranGoster("Ana Sayfa")
        o = a.anaOzet
        ozetler[ay_metni] = o
        gozlem("{} özeti: Toplam Gelir {}, Toplam Gider {}, Kalan Bakiye {} TL".format(
            ay_metni, tl_bicimle(o["gelir"]), tl_bicimle(o["gider"]), tl_bicimle(o["kalan"])))
    bakiye = a.kullanici.guncelBakiyeHesapla()
    gozlem("Güncel bakiye: {} TL (önce {} TL)".format(tl_bicimle(bakiye), tl_bicimle(onceki)))
    assert form_acik and sonuc is True
    assert ("15.10.2026", "Gider", "Kafe", "Market", "450,00") in satirlar
    k, e = ozetler["Kasım 2026"], ozetler["Ekim 2026"]
    assert k["gider"] == Decimal("0.00") and k["kalan"] == Decimal("5000.00")
    assert e["gelir"] == Decimal("0.00") and e["gider"] == Decimal("450.00") and e["kalan"] == Decimal("-450.00")
    assert bakiye == Decimal("4550.00") == onceki


def test_TD68_duzenlemede_tutarin_alt_siniri(kullanici_kur, gozlem):
    y = kullanici_kur()
    islem = y.islem.islemEkle(GIDER, "450,00", "Market", "15.11.2026", "Market")
    _, h0 = dene(gozlem, "islemDuzenle 0,00", y.islem.islemDuzenle, islem, "0,00", "Market", "15.11.2026")
    tutar0 = islem.tutar
    gozlem("islemDuzenle('0,00'): {}; işlem tutarı: {} TL".format(hata_metni(h0), tl_bicimle(tutar0)))
    _, h1 = dene(gozlem, "islemDuzenle 0,01", y.islem.islemDuzenle, islem, "0,01", "Market", "15.11.2026")
    tutar1 = y.islem.islemBul(islem.kimlik).tutar
    gozlem("islemDuzenle('0,01'): {}; işlem tutarı: {} TL".format(hata_metni(h1), tl_bicimle(tutar1)))
    assert h0 is not None and h0.mesaj == TUTAR_HATASI
    assert tutar0 == Decimal("450.00")
    assert h1 is None
    assert tutar1 == Decimal("0.01")


def test_TD69_islem_secmeden_duzenleme_ve_silme(uygulama, gozlem, ekran_al):
    a = giris_yapmis(uygulama)
    a.islemYonetici.islemEkle(GIDER, "450,00", "Market", "15.11.2026", "Market")
    a.islemYonetici.islemEkle(GIDER, "80,00", "Kafe", "16.11.2026", "Kafe")
    a.ekranGoster("İşlemler")
    onceki = tablo_satirlari(a)
    bakiye0 = a.kullanici.guncelBakiyeHesapla()
    sorular = []
    a.onayIste = lambda m: (sorular.append(m), True)[1]
    secim = a.tablo.selection()
    a.duzenlemeyiAc()
    mesaj1 = a.listeHata.get()
    form1 = a.formAcik
    sil_sonuc = a.seciliyiSil()
    mesaj2 = a.listeHata.get()
    sonra = tablo_satirlari(a)
    bakiye1 = a.kullanici.guncelBakiyeHesapla()
    gozlem("Seçili satır: {}; Düzenle sonrası uyarı: '{}', form açık: {}".format(list(secim), mesaj1, form1))
    gozlem("Sil sonrası uyarı: '{}'; seciliyiSil() dönüşü: {}; sorulan onay sayısı: {}".format(
        mesaj2, sil_sonuc, len(sorular)))
    gozlem("Tabloda {} satır: {}".format(len(sonra), satir_metni(sonra)))
    gozlem("Güncel bakiye: {} TL (önce {} TL); pencere hâlâ var: {}".format(
        tl_bicimle(bakiye1), tl_bicimle(bakiye0), bool(a.pencere.winfo_exists())))
    ekran_al(a, "secim_yok")
    assert len(onceki) == 2 and not secim
    assert sonra == onceki
    assert sil_sonuc is False and not sorular
    assert not form1
    assert len(a.kullanici.islemler) == 2
    assert bakiye1 == bakiye0
    assert a.pencere.winfo_exists()


# ---------- TD-70 ... TD-71 ----------

def _sinir_islemleri(islem_yonetici):
    islem_yonetici.islemEkle(GIDER, "50,00", "Kafe", "31.10.2026")
    islem_yonetici.islemEkle(GIDER, "100,00", "Market", "01.11.2026")
    islem_yonetici.islemEkle(GIDER, "200,00", "Market", "30.11.2026")
    islem_yonetici.islemEkle(GIDER, "60,00", "Kafe", "01.12.2026")


def test_TD70_ay_filtresinde_ayin_ilk_ve_son_gunu(kullanici_kur, gozlem):
    y = kullanici_kur()
    _sinir_islemleri(y.islem)
    sonuc = y.islem.islemleriListele(ay="2026-11")
    metin = ["{} {} {}".format(i.tarih.strftime("%d.%m.%Y"), i.kategori, tl_bicimle(i.tutar)) for i in sonuc]
    gozlem("Kasım 2026 filtresiyle dönen {} işlem: {}".format(len(sonuc), metin))
    assert metin == ["30.11.2026 Market 200,00", "01.11.2026 Market 100,00"]
    assert not any(i.tarih in (date(2026, 10, 31), date(2026, 12, 1)) for i in sonuc)


def test_TD71_sonuc_vermeyen_filtre(uygulama, gozlem, ekran_al):
    a = giris_yapmis(uygulama)
    a.islemYonetici.islemEkle(GIDER, "300,00", "Market", "15.10.2026")
    a.islemYonetici.islemEkle(GIDER, "450,00", "Market", "15.11.2026")
    a.islemYonetici.islemEkle(GIDER, "80,00", "Kafe", "16.11.2026")
    a.ekranGoster("İşlemler")
    a.filtreKategori.set("Kafe")
    a.listeyiYenile()
    kategori_sonrasi = len(tablo_satirlari(a))
    a.filtreAy.set("Ekim 2026")
    a.listeyiYenile()
    bos = tablo_satirlari(a)
    bos_mesaj = a.bosListeMetni.get()
    gozlem("Kafe filtresiyle {} satır; Kafe + Ekim 2026 filtresiyle {} satır; tablo altındaki yazı: '{}'".format(
        kategori_sonrasi, len(bos), bos_mesaj))
    gozlem("Pencere hâlâ var: {}".format(bool(a.pencere.winfo_exists())))
    ekran_al(a, "bos_filtre")
    a.filtreKategori.set(TUMU)
    a.filtreAy.set(TUMU)
    a.listeyiYenile()
    tum = tablo_satirlari(a)
    gozlem("Filtreler Tümü olunca tabloda {} satır: {}".format(len(tum), satir_metni(tum)))
    assert kategori_sonrasi == 1
    assert bos == []
    assert a.pencere.winfo_exists()
    assert len(tum) == 3


# ---------- TD-72 ... TD-75 ----------

def test_TD72_kategori_adi_siniri(kullanici_kur, gozlem):
    y = kullanici_kur()
    ilk = len(y.kullanici.kategoriler)
    _, h1 = dene(gozlem, "kategoriEkle ' '", y.butce.kategoriEkle, " ")
    k2, h2 = dene(gozlem, "kategoriEkle ' Y '", y.butce.kategoriEkle, " Y ")
    k3, h3 = dene(gozlem, "kategoriEkle 'Marketler'", y.butce.kategoriEkle, "Marketler")
    adlar = [k.ad for k in y.kullanici.kategoriler]
    gozlem("Başlangıçtaki kategori sayısı: {}".format(ilk))
    gozlem("kategoriEkle(' '): {}".format(hata_metni(h1)))
    gozlem("kategoriEkle(' Y '): {}; eklenen ad: {}".format(hata_metni(h2), repr(k2.ad) if k2 else None))
    gozlem("kategoriEkle('Marketler'): {}; eklenen ad: {}".format(hata_metni(h3), repr(k3.ad) if k3 else None))
    gozlem("Kategori sayısı: {}; son kategoriler: {}".format(len(adlar), adlar[-3:]))
    assert ilk == 8
    assert h1 is not None and h1.mesaj == "Kategori adı boş bırakılamaz"
    assert h2 is None and k2 is not None and k2.ad == "Y"
    assert h3 is None and k3 is not None and k3.ad == "Marketler"
    assert "Market" in adlar and "Marketler" in adlar
    assert len(adlar) == 10


def test_TD73_limitin_alt_siniri(kullanici_kur, gozlem):
    y = kullanici_kur()
    _, h0 = dene(gozlem, "limitBelirle 0,00", y.butce.limitBelirle, "Market", "2026-11", "0,00")
    limitler0 = len(y.kullanici.limitler)
    gozlem("limitBelirle('0,00'): {}; kayıtlı limit sayısı: {}".format(hata_metni(h0), limitler0))
    lim, h1 = dene(gozlem, "limitBelirle 0,01", y.butce.limitBelirle, "Market", "2026-11", "0,01")
    gozlem("limitBelirle('0,01'): {}; Market Kasım 2026 limiti: {} TL".format(
        hata_metni(h1), tl_bicimle(lim.limitTutari) if lim else None))
    y.islem.islemEkle(GIDER, "0,01", "Market", "15.11.2026")
    kontrol = y.butce.limitKontrolEt("Market", "2026-11")
    gozlem("0,01 TL Market gideri sonrası limitKontrolEt(): ({}, {})".format(kontrol[0], tl_bicimle(kontrol[1])))
    assert h0 is not None
    assert limitler0 == 0
    assert h1 is None and lim is not None and lim.limitTutari == Decimal("0.01")
    assert lim.kategori == "Market" and lim.ay == "2026-11"
    assert kontrol == ("SARI", Decimal("0.00"))


def test_TD74_hedef_tutarinin_alt_siniri(kullanici_kur, gozlem):
    y = kullanici_kur()
    _, h0 = dene(gozlem, "hedefOlustur 0,00", y.hedef.hedefOlustur, "Telefon", "0,00")
    sayi0 = len(y.hedef.hedefleriListele())
    gozlem("hedefOlustur('Telefon', '0,00'): {}; hedef sayısı: {}".format(hata_metni(h0), sayi0))
    h, h1 = dene(gozlem, "hedefOlustur 0,01", y.hedef.hedefOlustur, "Telefon", "0,01")
    liste = y.hedef.hedefleriListele()
    gozlem("hedefOlustur('Telefon', '0,01'): {}; hedef sayısı: {}".format(hata_metni(h1), len(liste)))
    oran = liste[0].ilerlemeOrani() if liste else None
    gozlem("Hedef: {}; hedef tutar {} TL, birikmiş {} TL, ilerleme %{}".format(
        liste[0].ad if liste else None, tl_bicimle(liste[0].hedefTutar) if liste else None,
        tl_bicimle(liste[0].birikenTutar) if liste else None, oran))
    assert h0 is not None and sayi0 == 0
    assert h1 is None and len(liste) == 1
    assert liste[0].ad == "Telefon" and liste[0].hedefTutar == Decimal("0.01")
    assert liste[0].birikenTutar == Decimal("0.00")
    assert oran == 0




# ---------- TD-75 ... TD-77 ----------

def test_TD75_hic_rozeti_olmayan_yeni_kullanici(uygulama, gozlem, ekran_al):
    a = giris_yapmis(uygulama)
    a.ekranGoster("Rozetler")
    satirlar = dict(a.rozetSatirlari)
    simgeler = []
    for c in _tum_bilesenler(a.icerik):
        if c.winfo_class() == "Canvas":
            ogeler = c.find_all()
            simgeler.append(c.itemcget(ogeler[0], "fill") if ogeler else None)
    seri = [y for y in ekran_yazilari(a) if y.startswith("Kayıt serisi")]
    gozlem("Rozet satırları: {}".format(satirlar))
    gozlem("Simge renkleri: {}; seri sayacı: {}; pencere hâlâ var: {}".format(
        simgeler, seri, bool(a.pencere.winfo_exists())))
    ekran_al(a, "rozetler_bos")
    assert a.aktifEkran == "Rozetler" and a.pencere.winfo_exists()
    assert set(satirlar) == {ROZET_DISIPLINLI, ROZET_HEDEF_AVCISI, ROZET_DUZENLI}
    assert all(d.startswith("Kilitli") for d in satirlar.values())
    assert not any(re_tarih in d for d in satirlar.values() for re_tarih in ("Kazanıldı", "2026"))
    assert len(simgeler) == 3 and all(s == "#cccccc" for s in simgeler)
    assert seri == ["Kayıt serisi: 0 / 30 gün"]


def test_TD76_csv_de_ayin_ilk_ve_son_gunu(uygulama, gozlem, tmp_path, ekran_al):
    a = giris_yapmis(uygulama)
    _sinir_islemleri(a.islemYonetici)
    klasor = tmp_path / "disari"
    klasor.mkdir()
    a.csvKlasoru = str(klasor)
    secilen = rapor_ayi_sec(a, "Kasım 2026")
    yol = a.csvDisaAktar()
    dosyalar = sorted(os.listdir(klasor))
    gozlem("Seçilen ay: {}; csvDisaAktar() dönüşü: {}; mesaj: '{}'".format(secilen, yol, a.csvMesaj.get()))
    gozlem("Klasördeki dosyalar: {}".format(dosyalar))
    ekran_al(a, "csv_kasim")
    assert dosyalar == ["islemler_2026_11.csv"]
    with open(klasor / "islemler_2026_11.csv", encoding="utf-8-sig", newline="") as f:
        satirlar = list(csv.reader(f, delimiter=";"))
    gozlem("CSV satırları: {}".format(satirlar))
    govde = satirlar[1:]
    assert satirlar[0] == ["Tarih", "Tür", "Kategori", "Açıklama", "Tutar"]
    assert len(govde) == 2
    assert sorted((s[0], s[2], s[4]) for s in govde) == [("01.11.2026", "Market", "100,00"),
                                                         ("30.11.2026", "Market", "200,00")]
    assert not any(s[0] in ("31.10.2026", "01.12.2026") for s in govde)


def test_TD77_klasor_secmeden_vazgecme(uygulama, gozlem, tmp_path, ekran_al):
    a = giris_yapmis(uygulama)
    a.islemYonetici.islemEkle(GIDER, "100,00", "Market", "01.11.2026")
    a.islemYonetici.islemEkle(GIDER, "200,00", "Market", "30.11.2026")
    secilen = rapor_ayi_sec(a, "Kasım 2026")
    sorulan = []
    # Kaydetme penceresinde Vazgeç: asksaveasfilename boş metin döndürür.
    a.csvYoluSor = lambda dosyaAdi: (sorulan.append(dosyaAdi), "")[1]
    sonuc = a.csvDisaAktar()
    csv_dosyalari = []
    for kok, _, dosyalar in os.walk(tmp_path):
        csv_dosyalari += [d for d in dosyalar if d.endswith(".csv")]
    gozlem("Seçilen ay: {}; önerilen dosya adı: {}; csvDisaAktar() dönüşü: {}; mesaj: '{}'".format(
        secilen, sorulan, sonuc, a.csvMesaj.get()))
    gozlem("Açık ekran: {}; pencere hâlâ var: {}; bulunan CSV dosyaları: {}".format(
        a.aktifEkran, bool(a.pencere.winfo_exists()), csv_dosyalari))
    ekran_al(a, "vazgecildi")
    assert sorulan == ["islemler_2026_11.csv"]
    assert sonuc is None
    assert csv_dosyalari == []
    assert a.aktifEkran == "Raporlar" and a.pencere.winfo_exists()
