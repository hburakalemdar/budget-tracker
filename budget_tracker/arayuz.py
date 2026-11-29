# Arayüz katmanı: yedi ekranı (Giriş, Ana Sayfa, İşlemler, Bütçe Limitleri, Tasarruf Hedefleri, Raporlar, Rozetler)
# tek Arayuz sınıfı yönetir. Kurallar yönetici sınıflarındadır; burada yalnız çağırma sırası ve gösterim var.

import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .csv_aktarici import CsvAktarici, csv_dosya_adi
from .model import (GELIR, GIDER, ROZET_ACIKLAMALARI, ROZET_DISIPLINLI, ROZET_DUZENLI, ROZET_HEDEF_AVCISI,
                    SERI_HEDEFI, ay_anahtari, onceki_ay, tl_bicimle)
from .yoneticiler import (ButceYonetici, GirdiHatasi, HedefYonetici, IslemYonetici, KullaniciYonetici,
                          RozetYonetici)

YESIL = "#1f6b45"
ACIK_YESIL = "#e8f3ec"
SARI = "#f2c230"
ACIK_SARI = "#fff6d6"
KIRMIZI = "#c0392b"
ACIK_KIRMIZI = "#fde3e0"
GRI = "#8a8a8a"
AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim",
         "Kasım", "Aralık"]
TUMU = "Tümü"
MENU = ["Ana Sayfa", "İşlemler", "Bütçe Limitleri", "Tasarruf Hedefleri", "Raporlar", "Rozetler"]
GRAFIK_RENKLERI = ["#1f6b45", "#4f9d69", "#86c29c", "#f2c230", "#e08e2b", "#c0392b", "#6c7a89", "#9b59b6"]


# Verilen aydan bir sonraki ayın anahtarını döndürür ("2026-12" -> "2027-01").
def sonraki_ay(ay):
    yil, a = int(ay[:4]), int(ay[5:7])
    if a == 12:
        return "{:04d}-01".format(yil + 1)
    return "{:04d}-{:02d}".format(yil, a + 1)


# "2026-11" anahtarını ekranda görünen "Kasım 2026" metnine çevirir.
def ay_adi(ay):
    return "{} {}".format(AYLAR[int(ay[5:7]) - 1], ay[:4])


# Bugünün ayından 12 ay öncesini, 12 ay sonrasını ve kayıtlarda geçen ayları en yeni üstte listeler.
# Sonraki aylar, gelecek ayın limitini önceden girebilmek için listede (K-4).
def ay_listesi(kullanici, bugun):
    aylar = set()
    ay = ay_anahtari(bugun)
    for _ in range(12):
        aylar.add(ay)
        ay = onceki_ay(ay)
    ay = ay_anahtari(bugun)
    for _ in range(12):
        ay = sonraki_ay(ay)
        aylar.add(ay)
    for i in kullanici.islemler:
        aylar.add(ay_anahtari(i.tarih))
    for l in kullanici.limitler:
        aylar.add(l.ay)
    return sorted(aylar, reverse=True)


class Arayuz:
    # Pencereyi kurar ve giriş ekranını açar. bugun, rozet ve varsayılan tarih için kullanılan gündür.
    def __init__(self, pencere, depo, bugun):
        self.pencere = pencere
        self.depo = depo
        self.bugun = bugun
        self.kullaniciYonetici = KullaniciYonetici(depo)
        self.kullanici = None
        self.aktifEkran = None
        self.csvKlasoru = None
        self.pencere.title("Budget Tracker")
        self.pencere.geometry("1000x640")
        self.pencere.minsize(900, 600)
        # macOS karanlık modda Tk yazıları beyaz çizer; arka plan beyaz olduğu için rengi açıkça veriyoruz.
        for bilesen in ("Label", "Radiobutton", "Checkbutton"):
            self.pencere.option_add("*{}.foreground".format(bilesen), "#222222")
        self.pencere.option_add("*Radiobutton.selectColor", "white")
        stil = ttk.Style(self.pencere)
        try:
            stil.theme_use("clam")
        except tk.TclError:
            pass
        stil.configure("Yesil.TButton", background=YESIL, foreground="white")
        stil.map("Yesil.TButton", background=[("active", "#17553a")])
        stil.configure("Yesil.Horizontal.TProgressbar", background=YESIL)
        # Hatalı alanın kırmızı çerçevesi (Tasarım Dokümanı, Bölüm 7; FOG-05).
        for tur in ("TEntry", "TCombobox"):
            stil.configure("Hata." + tur, bordercolor=KIRMIZI, lightcolor=KIRMIZI, darkcolor=KIRMIZI)
        self.durumMetni = tk.StringVar()
        self.kok = tk.Frame(self.pencere, bg="white")
        self.kok.pack(fill="both", expand=True)
        self.durumCubugu = tk.Label(self.pencere, textvariable=self.durumMetni, bg=ACIK_YESIL, fg=YESIL,
                                    anchor="w", padx=10)
        self.ekranGoster("Giriş")

    # ---------- ortak yardımcılar ----------

    # İstenen ekranı açar; giriş dışındaki ekranlarda sol menüyü de kurar.
    def ekranGoster(self, ad):
        for w in self.kok.winfo_children():
            w.destroy()
        self.aktifEkran = ad
        if ad == "Giriş":
            self._girisEkrani()
            self.pencere.after(30, self._girisleriYenidenCiz)
            return
        menu = tk.Frame(self.kok, bg=YESIL, width=190)
        menu.pack(side="left", fill="y")
        menu.pack_propagate(False)
        tk.Label(menu, text="Budget Tracker", bg=YESIL, fg="white", font=("Helvetica", 15, "bold"),
                 pady=18).pack(fill="x")
        self.menuDugmeleri = {}
        for ekran in MENU:
            secili = ekran == ad
            d = tk.Label(menu, text="  " + ekran, anchor="w", padx=8, pady=8, cursor="hand2",
                         bg="white" if secili else YESIL, fg=YESIL if secili else "white",
                         font=("Helvetica", 12, "bold" if secili else "normal"))
            d.pack(fill="x", padx=6, pady=1)
            d.bind("<Button-1>", lambda e, x=ekran: self.ekranGoster(x))
            self.menuDugmeleri[ekran] = d
        cikis = tk.Label(menu, text="  Çıkış Yap", anchor="w", padx=8, pady=8, bg=YESIL, fg="white",
                         cursor="hand2", font=("Helvetica", 12))
        cikis.pack(side="bottom", fill="x", padx=6, pady=12)
        cikis.bind("<Button-1>", lambda e: self.cikisYap())
        self.cikisDugmesi = cikis
        self.icerik = tk.Frame(self.kok, bg="white", padx=22, pady=16)
        self.icerik.pack(side="left", fill="both", expand=True)
        tk.Label(self.icerik, text=ad, bg="white", fg="#222", font=("Helvetica", 18, "bold"),
                 anchor="w").pack(fill="x", pady=(0, 10))
        {"Ana Sayfa": self._anaSayfa, "İşlemler": self._islemlerEkrani,
         "Bütçe Limitleri": self._limitlerEkrani, "Tasarruf Hedefleri": self._hedeflerEkrani,
         "Raporlar": self._raporlarEkrani, "Rozetler": self._rozetlerEkrani}[ad]()
        self.pencere.after(30, self._girisleriYenidenCiz)

    # macOS'ta yeni kurulan ekrandaki giriş kutuları ilk çizimde boş kalabiliyor; stillerini yeniden vererek
    # Tk'nin onları çizmesini sağlar (K-7).
    def _girisleriYenidenCiz(self):
        yigin = [self.kok]
        while yigin:
            w = yigin.pop()
            try:
                yigin.extend(w.winfo_children())
                if isinstance(w, ttk.Entry):
                    w.configure(style=w.cget("style") or w.winfo_class())
            except tk.TclError:
                continue

    # Hata mesajını ilgili alanın altındaki etikete kırmızı yazar (FOG-05).
    def hataGoster(self, mesaj, etiket=None):
        if etiket is not None:
            etiket.set(mesaj)
        else:
            messagebox.showerror("Hata", mesaj, parent=self.pencere)

    # Limit uyarısını gösterir: SARI %80'e ulaştı, KIRMIZI limit aşıldı ve aşım miktarı (FG-10).
    def uyariGoster(self, seviye, asim, kategori):
        if seviye == "SARI":
            self.sonUyari = "{}: %80'e ulaştı".format(kategori)
        elif seviye == "KIRMIZI":
            self.sonUyari = "{} limiti aşıldı: {} TL aşıldı".format(kategori, tl_bicimle(asim))
        else:
            self.sonUyari = ""
            return
        self.bildirimGoster(self.sonUyari, seviye)

    # Pencerenin altındaki durum çubuğunda kısa bir bildirim gösterir.
    def bildirimGoster(self, mesaj, seviye=None):
        renk = {"SARI": (ACIK_SARI, "#7a5c00"), "KIRMIZI": (ACIK_KIRMIZI, KIRMIZI)}.get(seviye, (ACIK_YESIL, YESIL))
        self.durumCubugu.configure(bg=renk[0], fg=renk[1])
        self.durumMetni.set(mesaj)
        self.durumCubugu.pack(side="bottom", fill="x", before=self.kok)

    # Kullanıcıdan Evet/Hayır onayı alır; testlerde bu metot değiştirilerek cevap verilir.
    def onayIste(self, mesaj):
        return messagebox.askyesno("Onay", mesaj, parent=self.pencere)

    # Kullanıcıya CSV'nin kaydedileceği yolu sorar; testlerde csvKlasoru verilirse sormaz.
    def csvYoluSor(self, dosyaAdi):
        if self.csvKlasoru is not None:
            return os.path.join(self.csvKlasoru, dosyaAdi)
        return filedialog.asksaveasfilename(parent=self.pencere, initialfile=dosyaAdi, defaultextension=".csv",
                                            filetypes=[("CSV dosyası", "*.csv")])

    # Giriş kutusunu hatalıysa kırmızı çerçeveli, değilse normal stile çevirir.
    def alanIsaretle(self, alan, hatali):
        if alan is None:
            return
        tur = "TCombobox" if isinstance(alan, ttk.Combobox) else "TEntry"
        alan.configure(style=("Hata." + tur) if hatali else tur)

    # Kırmızı yazılı hata etiketi oluşturur ve bağlı metin değişkenini döndürür.
    def _hataEtiketi(self, ust, **paket):
        degisken = tk.StringVar()
        # Uzun mesaj dar formda kesilmesin diye etiketin gerçek genişliğinde alt satıra kaydırılır (K-5).
        etiket = tk.Label(ust, textvariable=degisken, fg=KIRMIZI, bg=ust["bg"], anchor="w", justify="left",
                          font=("Helvetica", 11))
        etiket.pack(fill="x", **paket)
        etiket.bind("<Configure>", lambda e: etiket.configure(wraplength=max(e.width - 6, 50)))
        return degisken

    # Etiketli bir giriş alanı oluşturur.
    def _alan(self, ust, etiket, degisken, gizli=False, genislik=32):
        tk.Label(ust, text=etiket, bg=ust["bg"], anchor="w").pack(fill="x", pady=(6, 0))
        e = ttk.Entry(ust, textvariable=degisken, width=genislik, show="•" if gizli else "")
        e.pack(fill="x")
        return e

    # Yöneticileri aktif kullanıcıyla kurar.
    def _yoneticileriKur(self):
        self.islemYonetici = IslemYonetici(self.depo, self.kullanici)
        self.butceYonetici = ButceYonetici(self.depo, self.kullanici)
        self.hedefYonetici = HedefYonetici(self.depo, self.kullanici)
        self.rozetYonetici = RozetYonetici(self.depo, self.kullanici)

    # Ay seçici kutusu oluşturur; seçim değişince verilen fonksiyonu çağırır.
    def _aySecici(self, ust, degisken, degisince):
        aylar = ay_listesi(self.kullanici, self.bugun)
        self._ayHaritasi = {ay_adi(a): a for a in aylar}
        if degisken.get() not in self._ayHaritasi:
            degisken.set(ay_adi(ay_anahtari(self.bugun)))
        kutu = ttk.Combobox(ust, textvariable=degisken, values=[ay_adi(a) for a in aylar], state="readonly",
                            width=16)
        kutu.bind("<<ComboboxSelected>>", lambda e: degisince())
        return kutu

    # Seçili ay metnini "YYYY-AA" anahtarına çevirir.
    def _seciliAy(self, degisken):
        return self._ayHaritasi.get(degisken.get(), ay_anahtari(self.bugun))

    # ---------- Giriş ekranı (UC1, UC2) ----------

    # Giriş Yap ve Kayıt Ol sekmelerini kurar.
    def _girisEkrani(self):
        self.durumCubugu.pack_forget()
        kutu = tk.Frame(self.kok, bg="white", padx=30, pady=20, highlightthickness=1,
                        highlightbackground="#cccccc")
        kutu.place(relx=0.5, rely=0.45, anchor="center", width=400)
        tk.Label(kutu, text="Budget Tracker", bg="white", fg=YESIL, font=("Helvetica", 20, "bold")).pack()
        self.sekmeler = ttk.Notebook(kutu)
        self.sekmeler.pack(fill="both", expand=True, pady=10)
        g = tk.Frame(self.sekmeler, bg="white", padx=12, pady=8)
        k = tk.Frame(self.sekmeler, bg="white", padx=12, pady=8)
        self.sekmeler.add(g, text="Giriş Yap")
        self.sekmeler.add(k, text="Kayıt Ol")

        self.girisEposta = tk.StringVar()
        self.girisSifre = tk.StringVar()
        self._alan(g, "E-posta", self.girisEposta)
        self._alan(g, "Şifre", self.girisSifre, gizli=True)
        self.girisHata = self._hataEtiketi(g, pady=(6, 0))
        self.girisBilgi = tk.StringVar()
        tk.Label(g, textvariable=self.girisBilgi, fg=YESIL, bg="white", anchor="w").pack(fill="x")
        ttk.Button(g, text="Giriş Yap", style="Yesil.TButton", command=self.girisYap).pack(fill="x", pady=6)
        b = tk.Label(g, text="Hesabınız yok mu? Kayıt Ol", fg=YESIL, bg="white", cursor="hand2")
        b.pack()
        b.bind("<Button-1>", lambda e: self.sekmeler.select(1))

        self.kayitAd = tk.StringVar()
        self.kayitEposta = tk.StringVar()
        self.kayitSifre = tk.StringVar()
        self.kayitAlanlari = {"ad": self._alan(k, "Kullanıcı adı", self.kayitAd),
                              "eposta": self._alan(k, "E-posta", self.kayitEposta),
                              "sifre": self._alan(k, "Şifre (en az 8 karakter)", self.kayitSifre, gizli=True)}
        self.kayitHata = self._hataEtiketi(k, pady=(6, 0))
        ttk.Button(k, text="Kayıt Ol", style="Yesil.TButton", command=self.kayitOl).pack(fill="x", pady=6)

    # Kayıt Ol düğmesi: bilgileri KullaniciYonetici'ye gönderir, başarılıysa giriş sekmesine geçer (UC1).
    def kayitOl(self):
        self.kayitHata.set("")
        for alan in self.kayitAlanlari.values():
            self.alanIsaretle(alan, False)
        try:
            self.kullaniciYonetici.kayitOl(self.kayitAd.get(), self.kayitEposta.get(), self.kayitSifre.get())
        except GirdiHatasi as h:
            self.hataGoster(h.mesaj, self.kayitHata)
            self.alanIsaretle(self.kayitAlanlari.get(h.alan), True)
            return False
        eposta = self.kayitEposta.get().strip()
        # Giriş ekranı yeniden kurulur: macOS'ta sekme değiştirince Giriş Yap sekmesinin içi boyanmıyordu (K-6).
        self.ekranGoster("Giriş")
        self.girisEposta.set(eposta)
        self.girisBilgi.set("Kayıt tamamlandı, giriş yapabilirsiniz.")
        return True

    # Giriş Yap düğmesi: doğruysa ana sayfayı açar; yeni ayın ilk girişinde ay sonu rozetine bakar (UC2, FG-15).
    def girisYap(self):
        self.girisHata.set("")
        self.girisBilgi.set("")
        try:
            self.kullanici = self.kullaniciYonetici.girisYap(self.girisEposta.get(), self.girisSifre.get(),
                                                             self.bugun)
        except GirdiHatasi as h:
            self.hataGoster(h.mesaj, self.girisHata)
            return False
        self._yoneticileriKur()
        self.ekranGoster("Ana Sayfa")
        rozet = self.rozetYonetici.giristeAySonuKontrol(self.kullaniciYonetici.oncekiGirisTarihi, self.bugun)
        if rozet is not None:
            self.bildirimGoster("Tebrikler! \"{}\" rozetini kazandınız.".format(rozet.ad))
        return True

    # Çıkış Yap: aktif kullanıcıyı bırakır ve giriş ekranına döner (UC3).
    def cikisYap(self):
        self.kullaniciYonetici.cikisYap()
        self.kullanici = None
        self.ekranGoster("Giriş")

    # ---------- Ana Sayfa ----------

    # Kullanıcı adı, güncel bakiye, özet kutuları, limit uyarıları, son işlemler ve kayıt serisi.
    def _anaSayfa(self):
        ust = tk.Frame(self.icerik, bg="white")
        ust.pack(fill="x")
        self.hosgeldinMetni = "Merhaba, {}".format(self.kullanici.kullaniciAdi)
        self.bakiyeMetni = "Güncel bakiye: {} TL".format(tl_bicimle(self.kullanici.guncelBakiyeHesapla()))
        tk.Label(ust, text=self.hosgeldinMetni, bg="white", font=("Helvetica", 13)).pack(side="left")
        tk.Label(ust, text=self.bakiyeMetni, bg="white", fg=YESIL, font=("Helvetica", 15, "bold")).pack(
            side="right")
        satir = tk.Frame(self.icerik, bg="white")
        satir.pack(fill="x", pady=8)
        tk.Label(satir, text="Ay:", bg="white").pack(side="left")
        self.anaAy = getattr(self, "anaAy", tk.StringVar())
        self._aySecici(satir, self.anaAy, lambda: self.ekranGoster("Ana Sayfa")).pack(side="left", padx=6)
        ttk.Button(satir, text="Yeni İşlem", style="Yesil.TButton",
                   command=lambda: self._yeniIslemAc()).pack(side="right")

        ay = self._seciliAy(self.anaAy)
        self.anaOzet = self.butceYonetici.aylikOzet(ay)
        kutular = tk.Frame(self.icerik, bg="white")
        kutular.pack(fill="x", pady=6)
        for baslik, anahtar, renk in (("Toplam Gelir", "gelir", YESIL), ("Toplam Gider", "gider", KIRMIZI),
                                      ("Kalan Bakiye", "kalan", "#222")):
            f = tk.Frame(kutular, bg="#f6f6f6", padx=14, pady=10)
            f.pack(side="left", expand=True, fill="x", padx=4)
            tk.Label(f, text=baslik, bg="#f6f6f6", fg="#555").pack(anchor="w")
            tk.Label(f, text="{} TL".format(tl_bicimle(self.anaOzet[anahtar])), bg="#f6f6f6", fg=renk,
                     font=("Helvetica", 15, "bold")).pack(anchor="w")

        self.anaUyarilar = []
        for d in self.butceYonetici.limitDurumlari(ay):
            if d["seviye"] == "SARI":
                metin = "{}: %80'e ulaştı ({} / {} TL)".format(d["kategori"], tl_bicimle(d["harcama"]),
                                                                        tl_bicimle(d["limit"]))
                tk.Label(self.icerik, text=metin, bg=ACIK_SARI, fg="#7a5c00", anchor="w", padx=10,
                         pady=5).pack(fill="x", pady=2)
            elif d["seviye"] == "KIRMIZI":
                metin = "{}: limit aşıldı, {} TL aşıldı ({} / {} TL)".format(
                    d["kategori"], tl_bicimle(d["asim"]), tl_bicimle(d["harcama"]), tl_bicimle(d["limit"]))
                tk.Label(self.icerik, text=metin, bg=ACIK_KIRMIZI, fg=KIRMIZI, anchor="w", padx=10,
                         pady=5).pack(fill="x", pady=2)
            else:
                continue
            self.anaUyarilar.append(metin)

        tk.Label(self.icerik, text="Son işlemler", bg="white", font=("Helvetica", 12, "bold"),
                 anchor="w").pack(fill="x", pady=(10, 2))
        son = self.islemYonetici.islemleriListele()[:5]
        if not son:
            tk.Label(self.icerik, text="Henüz kayıtlı işleminiz yok", bg="white", fg=GRI, anchor="w").pack(fill="x")
        for i in son:
            renk = KIRMIZI if i.giderMi() else YESIL
            isaret = "-" if i.giderMi() else "+"
            tk.Label(self.icerik, text="{}   {}   {}   {}{} TL".format(
                i.tarih.strftime("%d.%m.%Y"), i.kategori, i.aciklama, isaret, tl_bicimle(i.tutar)),
                bg="white", fg=renk, anchor="w").pack(fill="x")
        tum = tk.Label(self.icerik, text="Tümünü gör", fg=YESIL, bg="white", cursor="hand2", anchor="w")
        tum.pack(fill="x")
        tum.bind("<Button-1>", lambda e: self.ekranGoster("İşlemler"))

        seri = self._guncelSeri()
        f = tk.Frame(self.icerik, bg="white")
        f.pack(fill="x", pady=(14, 0))
        self.seriMetni = "Kayıt serisi: {} / {} gün".format(seri, SERI_HEDEFI)
        tk.Label(f, text=self.seriMetni, bg="white").pack(anchor="w")
        ttk.Progressbar(f, maximum=SERI_HEDEFI, value=min(seri, SERI_HEDEFI),
                        style="Yesil.Horizontal.TProgressbar").pack(fill="x")

    # Seri dün ya da bugün sürdüyse sayacı, kopmuşsa 0'ı döndürür (yalnız gösterim için).
    def _guncelSeri(self):
        son = self.kullanici.sonKayitTarihi
        if son is None or (self.bugun - son).days > 1:
            return 0
        return self.kullanici.ardisikGun

    # Ana sayfadaki Yeni İşlem düğmesi: İşlemler ekranını açıp formu gösterir.
    def _yeniIslemAc(self):
        self.ekranGoster("İşlemler")
        self.formuAc()

    # ---------- İşlemler ekranı (UC4, UC5, UC6) ----------

    # Filtreler, işlem tablosu, Düzenle / Sil düğmeleri ve yeni işlem formu.
    def _islemlerEkrani(self):
        filtre = tk.Frame(self.icerik, bg="white")
        filtre.pack(fill="x")
        tk.Label(filtre, text="Kategori:", bg="white").pack(side="left")
        self.filtreKategori = getattr(self, "filtreKategori", tk.StringVar(value=TUMU))
        kat = ttk.Combobox(filtre, textvariable=self.filtreKategori, state="readonly", width=14,
                           values=[TUMU] + [k.ad for k in self.kullanici.kategoriler])
        kat.pack(side="left", padx=6)
        kat.bind("<<ComboboxSelected>>", lambda e: self.listeyiYenile())
        tk.Label(filtre, text="Ay:", bg="white").pack(side="left", padx=(12, 0))
        self.filtreAy = getattr(self, "filtreAy", tk.StringVar(value=TUMU))
        aylar = ay_listesi(self.kullanici, self.bugun)
        self._filtreAyHaritasi = {ay_adi(a): a for a in aylar}
        ay = ttk.Combobox(filtre, textvariable=self.filtreAy, state="readonly", width=14,
                          values=[TUMU] + [ay_adi(a) for a in aylar])
        ay.pack(side="left", padx=6)
        ay.bind("<<ComboboxSelected>>", lambda e: self.listeyiYenile())
        ttk.Button(filtre, text="Yeni İşlem", style="Yesil.TButton", command=self.formuAc).pack(side="right")

        govde = tk.Frame(self.icerik, bg="white")
        govde.pack(fill="both", expand=True, pady=8)
        sol = tk.Frame(govde, bg="white")
        sol.pack(side="left", fill="both", expand=True)
        self.tablo = ttk.Treeview(sol, columns=("tarih", "tur", "kategori", "aciklama", "tutar"),
                                  show="headings", height=14, selectmode="browse")
        for kolon, baslik, gen in (("tarih", "Tarih", 90), ("tur", "Tür", 60), ("kategori", "Kategori", 100),
                                   ("aciklama", "Açıklama", 160), ("tutar", "Tutar", 100)):
            self.tablo.heading(kolon, text=baslik)
            self.tablo.column(kolon, width=gen, anchor="e" if kolon == "tutar" else "w")
        self.tablo.tag_configure("gider", foreground=KIRMIZI)
        self.tablo.tag_configure("gelir", foreground=YESIL)
        self.tablo.pack(fill="both", expand=True)
        self.bosListeMetni = tk.StringVar()
        tk.Label(sol, textvariable=self.bosListeMetni, bg="white", fg=GRI).pack(fill="x")
        alt = tk.Frame(sol, bg="white")
        alt.pack(fill="x", pady=4)
        ttk.Button(alt, text="Düzenle", command=self.duzenlemeyiAc).pack(side="left")
        ttk.Button(alt, text="Sil", command=self.seciliyiSil).pack(side="left", padx=6)
        self.listeHata = tk.StringVar()
        tk.Label(alt, textvariable=self.listeHata, bg="white", fg=KIRMIZI).pack(side="left", padx=6)

        self.form = tk.Frame(govde, bg="#f6f6f6", padx=14, pady=10, width=300)
        self.formAcik = False
        self.duzenlenen = None
        self.listeyiYenile()

    # Tabloyu filtrelere göre yeniden doldurur; liste boşsa mesaj gösterir (FG-07, FG-08).
    def listeyiYenile(self):
        kategori = self.filtreKategori.get()
        kategori = None if kategori in ("", TUMU) else kategori
        ay = self.filtreAy.get()
        ay = None if ay in ("", TUMU) else self._filtreAyHaritasi.get(ay)
        self.tablo.delete(*self.tablo.get_children())
        self.listelenen = self.islemYonetici.islemleriListele(kategori, ay)
        for i in self.listelenen:
            self.tablo.insert("", "end", iid=str(i.kimlik), tags=("gider" if i.giderMi() else "gelir",),
                              values=(i.tarih.strftime("%d.%m.%Y"), "Gider" if i.giderMi() else "Gelir",
                                      i.kategori, i.aciklama, tl_bicimle(i.tutar)))
        if self.listelenen:
            self.bosListeMetni.set("")
        elif kategori is None and ay is None:
            self.bosListeMetni.set("Henüz kayıtlı işleminiz yok")
        else:
            self.bosListeMetni.set("Bu filtreye uygun işlem yok")

    # Yeni işlem formunu açar; islem verilirse düzenleme için doldurur.
    def formuAc(self, islem=None):
        for w in self.form.winfo_children():
            w.destroy()
        self.duzenlenen = islem
        tk.Label(self.form, text="İşlemi Düzenle" if islem else "Yeni İşlem", bg="#f6f6f6",
                 font=("Helvetica", 13, "bold")).pack(anchor="w")
        self.formTur = tk.StringVar(value=(islem.tur if islem else GIDER))
        tf = tk.Frame(self.form, bg="#f6f6f6")
        tf.pack(fill="x", pady=4)
        for deger, yazi in ((GELIR, "Gelir"), (GIDER, "Gider")):
            r = tk.Radiobutton(tf, text=yazi, value=deger, variable=self.formTur, bg="#f6f6f6")
            r.pack(side="left")
            if islem:
                r.configure(state="disabled")
        self.formTutar = tk.StringVar(value=tl_bicimle(islem.tutar) if islem else "")
        self.formTutarAlani = self._alan(self.form, "Tutar (TL)", self.formTutar, genislik=24)
        self.formTutarHata = self._hataEtiketi(self.form)
        tk.Label(self.form, text="Kategori", bg="#f6f6f6", anchor="w").pack(fill="x", pady=(6, 0))
        self.formKategori = tk.StringVar(value=islem.kategori if islem else "")
        self.formKategoriAlani = ttk.Combobox(self.form, textvariable=self.formKategori, state="readonly",
                                              values=[k.ad for k in self.kullanici.kategoriler])
        self.formKategoriAlani.pack(fill="x")
        self.formKategoriHata = self._hataEtiketi(self.form)
        self.formTarih = tk.StringVar(value=(islem.tarih if islem else self.bugun).strftime("%d.%m.%Y"))
        self.formTarihAlani = self._alan(self.form, "Tarih (GG.AA.YYYY)", self.formTarih, genislik=24)
        self.formTarihHata = self._hataEtiketi(self.form)
        self.formAciklama = tk.StringVar(value=islem.aciklama if islem else "")
        e = self._alan(self.form, "Açıklama (isteğe bağlı)", self.formAciklama, genislik=24)
        if islem:
            e.configure(state="disabled")
        d = tk.Frame(self.form, bg="#f6f6f6")
        d.pack(fill="x", pady=10)
        ttk.Button(d, text="Vazgeç", command=self.formuKapat).pack(side="left")
        ttk.Button(d, text="Kaydet", style="Yesil.TButton", command=self.formuKaydet).pack(side="right")
        if not self.formAcik:
            self.form.pack(side="right", fill="y", padx=(10, 0))
            self.formAcik = True

    # Formu kapatır.
    def formuKapat(self):
        self.form.pack_forget()
        self.formAcik = False
        self.duzenlenen = None

    # Kaydet: yeni işlemi ekler ya da seçilen işlemi günceller; ardından limit ve kayıt serisi kontrolü (UC4, UC13).
    def formuKaydet(self):
        for h in (self.formTutarHata, self.formKategoriHata, self.formTarihHata):
            h.set("")
        etiketler = {"tutar": self.formTutarHata, "kategori": self.formKategoriHata, "tarih": self.formTarihHata}
        alanlar = {"tutar": self.formTutarAlani, "kategori": self.formKategoriAlani, "tarih": self.formTarihAlani}
        for alan in alanlar.values():
            self.alanIsaretle(alan, False)
        self.sonUyari = ""
        try:
            if self.duzenlenen is None:
                islem = self.islemYonetici.islemEkle(self.formTur.get(), self.formTutar.get(),
                                                     self.formKategori.get(), self.formTarih.get(),
                                                     self.formAciklama.get())
            else:
                islem = self.duzenlenen
                self.islemYonetici.islemDuzenle(islem, self.formTutar.get(), self.formKategori.get(),
                                                self.formTarih.get())
        except GirdiHatasi as h:
            # Hatalı alanların hepsi birlikte gösterilir (K-2).
            for alan, mesaj in h.hatalar.items():
                self.hataGoster(mesaj, etiketler.get(alan, self.formTutarHata))
                self.alanIsaretle(alanlar.get(alan), True)
            return False
        yeni = self.duzenlenen is None
        self.formuKapat()
        self.listeyiYenile()
        if islem.giderMi():
            seviye, asim = self.butceYonetici.limitKontrolEt(islem.kategori, ay_anahtari(islem.tarih))
            self.uyariGoster(seviye, asim, islem.kategori)
        if yeni:
            rozet = self.rozetYonetici.kayitSerisiKontrol(self.bugun)
            if rozet is not None:
                self.bildirimGoster("Tebrikler! \"{}\" rozetini kazandınız.".format(rozet.ad))
            elif not self.sonUyari:
                self.bildirimGoster("İşlem kaydedildi.")
        elif not self.sonUyari:
            self.bildirimGoster("İşlem güncellendi.")
        return True

    # Tabloda seçili işlemi döndürür; seçim yoksa uyarı yazar.
    def _seciliIslem(self):
        self.listeHata.set("")
        secim = self.tablo.selection()
        if not secim:
            self.listeHata.set("Önce tablodan bir işlem seçin")
            return None
        return self.islemYonetici.islemBul(int(secim[0]))

    # Düzenle düğmesi: seçili işlemle formu doldurur (UC5, FG-05).
    def duzenlemeyiAc(self):
        islem = self._seciliIslem()
        if islem is not None:
            self.formuAc(islem)

    # Sil düğmesi: onay alınırsa seçili işlemi siler (UC5, FG-06).
    def seciliyiSil(self):
        islem = self._seciliIslem()
        if islem is None:
            return False
        if not self.onayIste("Bu işlemi silmek istiyor musunuz?"):
            return False
        self.islemYonetici.islemSil(islem)
        self.listeyiYenile()
        self.bildirimGoster("İşlem silindi.")
        return True

    # ---------- Bütçe Limitleri ekranı (UC7, UC8, UC13) ----------

    # Kategori başına limit alanı, harcama çubuğu ve durum yazısı.
    def _limitlerEkrani(self):
        satir = tk.Frame(self.icerik, bg="white")
        satir.pack(fill="x")
        tk.Label(satir, text="Ay:", bg="white").pack(side="left")
        self.limitAy = getattr(self, "limitAy", tk.StringVar())
        self._aySecici(satir, self.limitAy, lambda: self.ekranGoster("Bütçe Limitleri")).pack(side="left", padx=6)
        ay = self._seciliAy(self.limitAy)
        tablo = tk.Frame(self.icerik, bg="white")
        tablo.pack(fill="x", pady=8)
        for j, b in enumerate(("Kategori", "Aylık limit (TL)", "Harcama", "", "Durum")):
            tk.Label(tablo, text=b, bg="white", fg="#555", font=("Helvetica", 11, "bold")).grid(
                row=0, column=j, sticky="w", padx=4)
        self.limitAlanlari = {}
        self.limitDurumYazilari = {}
        self.limitHatalari = {}
        self.limitGirisleri = {}
        durumlar = {d["kategori"]: d for d in self.butceYonetici.limitDurumlari(ay)}
        for r, k in enumerate([k for k in self.kullanici.kategoriler if k.ad not in ("Burs", "Maaş")], start=1):
            d = durumlar.get(k.ad)
            degisken = tk.StringVar(value=tl_bicimle(d["limit"]) if d else "")
            self.limitAlanlari[k.ad] = degisken
            tk.Label(tablo, text=k.ad, bg="white").grid(row=r, column=0, sticky="w", padx=4, pady=3)
            e = ttk.Entry(tablo, textvariable=degisken, width=12)
            e.grid(row=r, column=1, sticky="w", padx=4)
            self.limitGirisleri[k.ad] = e
            harcama = self.butceYonetici.kategoriHarcamasi(k.ad, ay)
            tk.Label(tablo, text="{} TL".format(tl_bicimle(harcama)), bg="white").grid(row=r, column=2, sticky="e",
                                                                                      padx=4)
            cubuk = tk.Canvas(tablo, width=180, height=14, bg="#eeeeee", highlightthickness=0)
            cubuk.grid(row=r, column=3, padx=6)
            if d:
                oran = min(float(d["harcama"] / d["limit"]), 1.0)
                renk = {"YOK": YESIL, "SARI": SARI, "KIRMIZI": KIRMIZI}[d["seviye"]]
                cubuk.create_rectangle(0, 0, 180 * oran, 14, fill=renk, width=0)
                yazi = {"YOK": "Normal", "SARI": "%80'e ulaştı",
                        "KIRMIZI": "{} TL aşıldı".format(tl_bicimle(d["asim"]))}[d["seviye"]]
                yrenk = {"YOK": YESIL, "SARI": "#7a5c00", "KIRMIZI": KIRMIZI}[d["seviye"]]
            else:
                yazi, yrenk = "Limit yok", GRI
            self.limitDurumYazilari[k.ad] = yazi
            tk.Label(tablo, text=yazi, bg="white", fg=yrenk).grid(row=r, column=4, sticky="w", padx=4)
            hata = tk.StringVar()
            self.limitHatalari[k.ad] = hata
            tk.Label(tablo, textvariable=hata, bg="white", fg=KIRMIZI).grid(row=r, column=5, sticky="w")
        alt = tk.Frame(self.icerik, bg="white")
        alt.pack(fill="x", pady=6)
        ttk.Button(alt, text="Limitleri Kaydet", style="Yesil.TButton", command=self.limitleriKaydet).pack(
            side="left")
        tk.Label(alt, text="Yeşil: normal   Sarı: %80 ve üstü   Kırmızı: limit aşıldı", bg="white",
                 fg="#555").pack(side="left", padx=14)
        ek = tk.Frame(self.icerik, bg="white")
        ek.pack(fill="x", pady=10)
        tk.Label(ek, text="Yeni kategori:", bg="white").pack(side="left")
        self.yeniKategori = tk.StringVar()
        self.yeniKategoriAlani = ttk.Entry(ek, textvariable=self.yeniKategori, width=18)
        self.yeniKategoriAlani.pack(side="left", padx=6)
        ttk.Button(ek, text="Kategori Ekle", command=self.kategoriEkle).pack(side="left")
        self.kategoriHata = tk.StringVar()
        tk.Label(ek, textvariable=self.kategoriHata, bg="white", fg=KIRMIZI).pack(side="left", padx=8)

    # Limitleri Kaydet: değişen limitleri kaydeder; boş alan limiti kaldırır (UC8, FG-09).
    def limitleriKaydet(self):
        ay = self._seciliAy(self.limitAy)
        hatali = False
        for kategori, degisken in self.limitAlanlari.items():
            self.limitHatalari[kategori].set("")
            self.alanIsaretle(self.limitGirisleri.get(kategori), False)
            try:
                self.butceYonetici.limitBelirle(kategori, ay, degisken.get())
            except GirdiHatasi:
                self.limitHatalari[kategori].set("Limit 0'dan büyük bir sayı olmalıdır")
                self.alanIsaretle(self.limitGirisleri.get(kategori), True)
                hatali = True
        if hatali:
            return False
        self.ekranGoster("Bütçe Limitleri")
        self.bildirimGoster("Limitler kaydedildi.")
        return True

    # Kategori Ekle düğmesi: kullanıcının kendi kategorisini ekler (UC7, FG-18).
    def kategoriEkle(self):
        self.kategoriHata.set("")
        self.alanIsaretle(self.yeniKategoriAlani, False)
        try:
            kategori = self.butceYonetici.kategoriEkle(self.yeniKategori.get())
        except GirdiHatasi as h:
            self.hataGoster(h.mesaj, self.kategoriHata)
            self.alanIsaretle(self.yeniKategoriAlani, True)
            return False
        self.ekranGoster("Bütçe Limitleri")
        self.bildirimGoster("\"{}\" kategorisi eklendi.".format(kategori.ad))
        return True

    # ---------- Tasarruf Hedefleri ekranı (UC10, UC11, UC15) ----------

    # Yeni hedef formu ve her hedef için ilerleme çubuğu ile para ayırma alanı.
    def _hedeflerEkrani(self):
        bakiye = self.kullanici.guncelBakiyeHesapla()
        self.ayrilabilirMetni = "Ayrılabilir bakiye: {} TL".format(tl_bicimle(bakiye))
        tk.Label(self.icerik, text=self.ayrilabilirMetni, bg="white", fg=YESIL,
                 font=("Helvetica", 13, "bold"), anchor="w").pack(fill="x")
        yeni = tk.Frame(self.icerik, bg="#f6f6f6", padx=10, pady=8)
        yeni.pack(fill="x", pady=8)
        tk.Label(yeni, text="Yeni Hedef  Ad:", bg="#f6f6f6").pack(side="left")
        self.hedefAd = tk.StringVar()
        self.hedefAdAlani = ttk.Entry(yeni, textvariable=self.hedefAd, width=18)
        self.hedefAdAlani.pack(side="left", padx=4)
        tk.Label(yeni, text="Tutar (TL):", bg="#f6f6f6").pack(side="left")
        self.hedefTutar = tk.StringVar()
        self.hedefTutarAlani = ttk.Entry(yeni, textvariable=self.hedefTutar, width=12)
        self.hedefTutarAlani.pack(side="left", padx=4)
        ttk.Button(yeni, text="Hedef Oluştur", style="Yesil.TButton", command=self.hedefOlustur).pack(side="left")
        self.hedefHata = tk.StringVar()
        tk.Label(self.icerik, textvariable=self.hedefHata, bg="white", fg=KIRMIZI, anchor="w").pack(fill="x")
        self.paraAlanlari = {}
        self.paraHatalari = {}
        self.paraGirisleri = {}
        self.hedefYuzdeleri = {}
        hedefler = self.hedefYonetici.hedefleriListele()
        if not hedefler:
            tk.Label(self.icerik, text="Henüz tasarruf hedefiniz yok", bg="white", fg=GRI, anchor="w").pack(fill="x")
        for h in hedefler:
            kutu = tk.Frame(self.icerik, bg="white", highlightthickness=1, highlightbackground="#dddddd",
                            padx=10, pady=6)
            kutu.pack(fill="x", pady=4)
            ust = tk.Frame(kutu, bg="white")
            ust.pack(fill="x")
            yuzde = h.ilerlemeOrani()
            self.hedefYuzdeleri[h.kimlik] = yuzde
            tk.Label(ust, text=h.ad, bg="white", font=("Helvetica", 12, "bold")).pack(side="left")
            tk.Label(ust, text="%{:.0f}".format(yuzde) if yuzde == int(yuzde) else "%{:.2f}".format(yuzde),
                     bg="white").pack(side="left", padx=8)
            if h.tamamlandi:
                tk.Label(ust, text="Tamamlandı", bg=ACIK_YESIL, fg=YESIL, padx=6).pack(side="left")
            ttk.Progressbar(kutu, maximum=100, value=yuzde, style="Yesil.Horizontal.TProgressbar").pack(fill="x",
                                                                                                    pady=3)
            tk.Label(kutu, text="{} / {} TL   Kalan: {} TL".format(tl_bicimle(h.birikenTutar),
                                                                   tl_bicimle(h.hedefTutar),
                                                                   tl_bicimle(h.kalanTutar())),
                     bg="white", fg="#555").pack(anchor="w")
            if not h.tamamlandi:
                alt = tk.Frame(kutu, bg="white")
                alt.pack(fill="x")
                degisken = tk.StringVar()
                self.paraAlanlari[h.kimlik] = degisken
                e = ttk.Entry(alt, textvariable=degisken, width=12)
                e.pack(side="left")
                self.paraGirisleri[h.kimlik] = e
                ttk.Button(alt, text="Para Ayır", style="Yesil.TButton",
                           command=lambda x=h: self.paraAyir(x)).pack(side="left", padx=6)
                hata = tk.StringVar()
                self.paraHatalari[h.kimlik] = hata
                tk.Label(alt, textvariable=hata, bg="white", fg=KIRMIZI).pack(side="left")

    # Hedef Oluştur düğmesi (UC10, FG-13).
    def hedefOlustur(self):
        self.hedefHata.set("")
        alanlar = {"ad": self.hedefAdAlani, "hedefTutar": self.hedefTutarAlani}
        for alan in alanlar.values():
            self.alanIsaretle(alan, False)
        try:
            self.hedefYonetici.hedefOlustur(self.hedefAd.get(), self.hedefTutar.get())
        except GirdiHatasi as h:
            self.hataGoster(h.mesaj, self.hedefHata)
            self.alanIsaretle(alanlar.get(h.alan), True)
            return False
        self.ekranGoster("Tasarruf Hedefleri")
        self.bildirimGoster("Hedef oluşturuldu.")
        return True

    # Para Ayır düğmesi: tutarı hedefe ekler, hedef tamamlandıysa Hedef Avcısı rozetine bakar (UC11, UC15).
    def paraAyir(self, hedef):
        self.paraHatalari[hedef.kimlik].set("")
        self.alanIsaretle(self.paraGirisleri.get(hedef.kimlik), False)
        try:
            self.hedefYonetici.hedefeParaAyir(hedef, self.paraAlanlari[hedef.kimlik].get())
        except GirdiHatasi as h:
            self.hataGoster(h.mesaj, self.paraHatalari[hedef.kimlik])
            self.alanIsaretle(self.paraGirisleri.get(hedef.kimlik), True)
            return False
        rozet = self.rozetYonetici.hedefRozetiKontrol(hedef, self.bugun)
        self.ekranGoster("Tasarruf Hedefleri")
        if rozet is not None:
            self.bildirimGoster("Tebrikler! \"{}\" rozetini kazandınız.".format(rozet.ad))
        elif hedef.tamamlandi:
            self.bildirimGoster("\"{}\" hedefi tamamlandı.".format(hedef.ad))
        else:
            self.bildirimGoster("Para ayrıldı.")
        return True

    # ---------- Raporlar ekranı (UC9, UC14) ----------

    # Aylık özet, halka grafik, kategori tablosu ve CSV düğmesi.
    def _raporlarEkrani(self):
        satir = tk.Frame(self.icerik, bg="white")
        satir.pack(fill="x")
        tk.Label(satir, text="Ay:", bg="white").pack(side="left")
        self.raporAy = getattr(self, "raporAy", tk.StringVar())
        self._aySecici(satir, self.raporAy, lambda: self.ekranGoster("Raporlar")).pack(side="left", padx=6)
        ttk.Button(satir, text="CSV Olarak Dışa Aktar", command=self.csvDisaAktar).pack(side="right")
        self.csvMesaj = tk.StringVar()
        tk.Label(self.icerik, textvariable=self.csvMesaj, bg="white", fg=YESIL, anchor="e").pack(fill="x")
        ay = self._seciliAy(self.raporAy)
        o = self.butceYonetici.aylikOzet(ay)
        self.raporOzetMetni = "Toplam Gelir {} TL - Toplam Gider {} TL = Kalan Bakiye {} TL".format(
            tl_bicimle(o["gelir"]), tl_bicimle(o["gider"]), tl_bicimle(o["kalan"]))
        tk.Label(self.icerik, text=self.raporOzetMetni, bg="#f6f6f6", font=("Helvetica", 13), pady=10,
                 anchor="w", padx=10).pack(fill="x", pady=6)
        self.raporDagilim = self.butceYonetici.kategoriDagilimi(ay)
        govde = tk.Frame(self.icerik, bg="white")
        govde.pack(fill="both", expand=True)
        if not self.raporDagilim:
            tk.Label(govde, text="Bu ay gider yok", bg="white", fg=GRI).pack(anchor="w")
            return
        cizim = tk.Canvas(govde, width=240, height=240, bg="white", highlightthickness=0)
        cizim.pack(side="left", padx=10)
        baslangic = 90.0
        for n, (kategori, (tutar, yuzde)) in enumerate(self.raporDagilim.items()):
            aci = float(yuzde) * 3.6
            renk = GRAFIK_RENKLERI[n % len(GRAFIK_RENKLERI)]
            if aci >= 359.99:
                cizim.create_oval(20, 20, 220, 220, fill=renk, width=0)
            else:
                cizim.create_arc(20, 20, 220, 220, start=baslangic, extent=-aci, fill=renk, width=0)
            baslangic -= aci
        cizim.create_oval(70, 70, 170, 170, fill="white", width=0)
        tablo = ttk.Treeview(govde, columns=("kategori", "tutar", "yuzde"), show="headings", height=9)
        for kolon, baslik in (("kategori", "Kategori"), ("tutar", "Tutar"), ("yuzde", "Yüzde")):
            tablo.heading(kolon, text=baslik)
            tablo.column(kolon, width=120, anchor="w" if kolon == "kategori" else "e")
        for kategori, (tutar, yuzde) in self.raporDagilim.items():
            tablo.insert("", "end", values=(kategori, "{} TL".format(tl_bicimle(tutar)),
                                            "%{}".format(tl_bicimle(yuzde))))
        toplam = sum((y for _, y in self.raporDagilim.values()))
        tablo.insert("", "end", values=("Toplam", "{} TL".format(tl_bicimle(o["gider"])),
                                        "%{}".format(tl_bicimle(toplam))))
        tablo.pack(side="left", fill="both", expand=True, padx=10)

    # CSV Olarak Dışa Aktar: seçilen ayın işlemlerini kullanıcının seçtiği yere yazar (UC14, FG-19).
    def csvDisaAktar(self):
        ay = self._seciliAy(self.raporAy)
        islemler = sorted(self.islemYonetici.islemleriListele(None, ay), key=lambda i: (i.tarih, i.kimlik))
        if not islemler:
            self.csvMesaj.set("Bu ayda dışa aktarılacak işlem yok")
            return None
        yol = self.csvYoluSor(csv_dosya_adi(ay))
        if not yol:
            return None
        CsvAktarici().disaAktar(islemler, yol)
        self.csvMesaj.set("{} işlem {} dosyasına aktarıldı".format(len(islemler), os.path.basename(yol)))
        return yol

    # ---------- Rozetler ekranı (UC12) ----------

    # Kazanılan rozetler tarihle, kazanılmayanlar kilitli olarak; Düzenli Kayıtçı için seri sayacı.
    def _rozetlerEkrani(self):
        self.rozetSatirlari = {}
        kazanilan = {r.ad: r for r in self.rozetYonetici.rozetleriListele()}
        for ad in (ROZET_DISIPLINLI, ROZET_HEDEF_AVCISI, ROZET_DUZENLI):
            kutu = tk.Frame(self.icerik, bg="white", highlightthickness=1, highlightbackground="#dddddd",
                            padx=12, pady=8)
            kutu.pack(fill="x", pady=5)
            r = kazanilan.get(ad)
            simge = tk.Canvas(kutu, width=36, height=36, bg="white", highlightthickness=0)
            simge.pack(side="left")
            simge.create_oval(2, 2, 34, 34, fill=YESIL if r else "#cccccc", width=0)
            bilgi = tk.Frame(kutu, bg="white")
            bilgi.pack(side="left", padx=10)
            tk.Label(bilgi, text=ad, bg="white", font=("Helvetica", 12, "bold"),
                     fg="#222" if r else GRI).pack(anchor="w")
            if r:
                durum = "Kazanıldı: {}".format(r.kazanmaTarihi.strftime("%d.%m.%Y"))
            else:
                durum = "Kilitli: " + ROZET_ACIKLAMALARI[ad]
            self.rozetSatirlari[ad] = durum
            tk.Label(bilgi, text=durum, bg="white", fg=YESIL if r else GRI).pack(anchor="w")
            if ad == ROZET_DUZENLI:
                seri = self._guncelSeri()
                tk.Label(bilgi, text="Kayıt serisi: {} / {} gün".format(seri, SERI_HEDEFI), bg="white",
                         fg="#555").pack(anchor="w")
