# Testlerin ortak hazırlıkları. Her test kendi geçici veri.json dosyasıyla çalışır.
# Test adı test durumu numarasıyla başlar (test_TD05_... -> TD-05).
# gozlem("...") ile testte gerçekten görülen değerler kaydedilir; koşu sonunda KAYIT_DOSYASI
# ortam değişkeni verilmişse sonuç (geçti/kaldı) ve gözlemler JSON olarak yazılır.

import json
import os
import re
import subprocess
import sys
import time
import tkinter as tk
from datetime import datetime
from tkinter import ttk

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from budget_tracker.arayuz import Arayuz  # noqa: E402
from budget_tracker.veri_deposu import VeriDeposu  # noqa: E402
from budget_tracker.yoneticiler import (ButceYonetici, HedefYonetici, IslemYonetici,  # noqa: E402
                                        KullaniciYonetici, RozetYonetici)

_GOZLEMLER = {}
_SONUCLAR = {}


# Test fonksiyonunun adından test durumu numarasını çıkarır: test_TD05_x -> TD-05.
def td_no(ad):
    m = re.match(r"test_TD(\d+)", ad)
    return "TD-{:02d}".format(int(m.group(1))) if m else ad


@pytest.fixture
def gozlem(request):
    # Testte gerçekten görülen değeri kaydeder; belgedeki "gerçek sonuç" bu kayıtlardan yazılır.
    liste = _GOZLEMLER.setdefault(td_no(request.node.name), [])
    return liste.append


@pytest.fixture
def veri_yolu(tmp_path):
    # Teste özel boş veri dosyası yolu.
    return str(tmp_path / "veri.json")


@pytest.fixture
def depo(veri_yolu):
    # Boş veri dosyasıyla yüklenmiş VeriDeposu.
    d = VeriDeposu(veri_yolu)
    d.yukle()
    return d


class Yoneticiler:
    # Birim testleri için bir kullanıcının yöneticilerini bir arada tutar.
    def __init__(self, depo, kullanici):
        self.depo = depo
        self.kullanici = kullanici
        self.islem = IslemYonetici(depo, kullanici)
        self.butce = ButceYonetici(depo, kullanici)
        self.hedef = HedefYonetici(depo, kullanici)
        self.rozet = RozetYonetici(depo, kullanici)


@pytest.fixture
def kullanici_kur(depo):
    # Kullanıcıyı kaydedip giriş yaptırır ve yöneticilerini döndürür (birim testleri için).
    def kur(ad="ayse", eposta="ayse@ornek.com", sifre="butce2026", bugun=None):
        ky = KullaniciYonetici(depo)
        ky.kayitOl(ad, eposta, sifre)
        k = ky.girisYap(eposta, sifre, bugun or datetime(2026, 11, 29).date())
        return Yoneticiler(depo, k)
    return kur


@pytest.fixture
def uygulama(veri_yolu):
    # Arayuz'ü gerçek Tk penceresiyle açar. uygulama(bugun) her çağrıda yeni pencere açar (yeniden başlatma için).
    # EKRAN_KLASORU verilmişse pencere görünür olur ve ekran_al() ekran görüntüsü kaydeder.
    pencereler = []

    def ac(bugun=None, yol=None):
        p = tk.Tk()
        if not os.environ.get("EKRAN_KLASORU"):
            p.withdraw()
        d = VeriDeposu(yol or veri_yolu)
        d.yukle()
        a = Arayuz(p, d, bugun or datetime(2026, 11, 29).date())
        pencereler.append(p)
        p.update()
        return a

    yield ac
    for p in pencereler:
        try:
            p.destroy()
        except tk.TclError:
            pass


@pytest.fixture
def ekran_al(request):
    # Pencerenin ekran görüntüsünü EKRAN_KLASORU altına <TD-no>_<ad>.png olarak kaydeder.
    def al(arayuz, ad):
        klasor = os.environ.get("EKRAN_KLASORU")
        if not klasor:
            return None
        p = arayuz.pencere
        p.attributes("-topmost", True)
        for _ in range(30):
            p.update()
            time.sleep(0.03)
        x, y, w, h = p.winfo_rootx(), p.winfo_rooty(), p.winfo_width(), p.winfo_height()
        yol = os.path.join(klasor, "{}_{}.png".format(td_no(request.node.name), ad))
        subprocess.run(["screencapture", "-x", "-R{},{},{},{}".format(x, y, w, h), yol])
        # Görünen giriş kutularının pencere içindeki yerleri: ekran_kontrol.py bunların çizilip çizilmediğine bakar.
        kutular = []
        for b in _tum_bilesenler(p):
            try:
                if isinstance(b, ttk.Entry) and b.winfo_viewable():
                    kutular.append({"sinif": b.winfo_class(), "x": b.winfo_rootx() - x, "y": b.winfo_rooty() - y,
                                    "w": b.winfo_width(), "h": b.winfo_height()})
            except tk.TclError:
                continue
        with open(yol[:-4] + ".json", "w", encoding="utf-8") as f:
            json.dump({"pencere": [w, h], "kutular": kutular}, f)
        return yol
    return al


# ---------- arayüz yardımcıları ----------

# Kayıt Ol sekmesine geçer, formu doldurup gönderir; Arayuz.kayitOl() sonucunu döndürür.
def arayuz_kayit(a, ad, eposta, sifre):
    a.sekmeler.select(1)
    a.kayitAd.set(ad)
    a.kayitEposta.set(eposta)
    a.kayitSifre.set(sifre)
    return a.kayitOl()


# Giriş Yap sekmesini doldurup gönderir; Arayuz.girisYap() sonucunu döndürür.
def arayuz_giris(a, eposta, sifre):
    a.girisEposta.set(eposta)
    a.girisSifre.set(sifre)
    return a.girisYap()


# İşlemler ekranında Yeni İşlem formunu doldurup Kaydet'e basar; formuKaydet() sonucunu döndürür.
def arayuz_islem_ekle(a, tur, tutar, kategori, tarih, aciklama=""):
    if a.aktifEkran != "İşlemler":
        a.ekranGoster("İşlemler")
    a.formuAc()
    a.formTur.set(tur)
    a.formTutar.set(tutar)
    a.formKategori.set(kategori)
    a.formTarih.set(tarih)
    a.formAciklama.set(aciklama)
    return a.formuKaydet()


# Tablodaki satırların görünen değerlerini (Tarih, Tür, Kategori, Açıklama, Tutar) listeler.
def tablo_satirlari(a):
    return [tuple(a.tablo.item(i, "values")) for i in a.tablo.get_children()]


# Bir StringVar'a bağlı giriş kutusunu bulur.
def alan_bul(kok, degisken):
    for w in _tum_bilesenler(kok):
        try:
            if str(w.cget("textvariable")) == str(degisken):
                return w
        except tk.TclError:
            continue
    return None


# Giriş kutusunun çerçevesi kırmızı mı: ttk stilinin kenar rengine ya da tk vurgu rengine bakar.
def alan_kirmizi_mi(w):
    renkler = []
    if isinstance(w, ttk.Entry):
        stil = w.cget("style") or "TEntry"
        s = ttk.Style(w)
        for ozellik in ("bordercolor", "lightcolor", "darkcolor", "fieldbackground"):
            renkler.append(str(s.lookup(stil, ozellik)))
    else:
        for ozellik in ("highlightbackground", "highlightcolor"):
            try:
                renkler.append(str(w.cget(ozellik)))
            except tk.TclError:
                pass
    return any(_kirmizimsi(r) for r in renkler)


# Renk kodunun kırmızı tonda olup olmadığını söyler.
def _kirmizimsi(renk):
    renk = renk.strip().lower()
    if renk in ("red", "#ff0000"):
        return True
    m = re.match(r"^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$", renk)
    if not m:
        return False
    r, g, b = (int(x, 16) for x in m.groups())
    return r > 150 and g < 110 and b < 110


# Pencere içindeki bütün bileşenleri gezer.
def _tum_bilesenler(w):
    for c in w.winfo_children():
        yield c
        yield from _tum_bilesenler(c)


# Ekrandaki bütün etiketlerin yazılarını toplar (StringVar'a bağlı olanlar dahil).
def ekran_yazilari(a):
    yazilar = []
    for w in _tum_bilesenler(a.pencere):
        try:
            if w.winfo_class() in ("Label", "TLabel") and w.winfo_manager():
                metin = w.cget("text")
                if metin:
                    yazilar.append(str(metin))
        except tk.TclError:
            continue
    return yazilar


# ---------- sonuç kaydı ----------

@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    # Her testin sonucunu ve hata mesajını toplar.
    sonuc = yield
    rapor = sonuc.get_result()
    no = td_no(item.name)
    kayit = _SONUCLAR.setdefault(no, {"test": item.nodeid, "sonuc": "geçti", "hata": ""})
    if rapor.failed:
        kayit["sonuc"] = "kaldı"
        kayit["hata"] += (str(rapor.longrepr.reprcrash.message) if hasattr(rapor.longrepr, "reprcrash")
                          else str(rapor.longrepr))[:1500]
    elif rapor.skipped and rapor.when == "call":
        kayit["sonuc"] = "atlandı"


def pytest_sessionfinish(session, exitstatus):
    # KAYIT_DOSYASI verildiyse sonuçları ve gözlemleri JSON olarak yazar.
    yol = os.environ.get("KAYIT_DOSYASI")
    if not yol:
        return
    for no, kayit in _SONUCLAR.items():
        kayit["gozlemler"] = _GOZLEMLER.get(no, [])
    with open(yol, "w", encoding="utf-8") as f:
        json.dump({"zaman": datetime.now().isoformat(timespec="seconds"), "python": sys.version.split()[0],
                   "sonuclar": dict(sorted(_SONUCLAR.items()))}, f, ensure_ascii=False, indent=1)
