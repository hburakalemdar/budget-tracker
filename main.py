# Uygulamayı başlatır: python3 main.py [--veri veri.json] [--bugun GG.AA.YYYY]
# --bugun, rozetleri ve ay sonunu göstermek için uygulamanın "bugün" saydığı günü değiştirir.

import argparse
import os
import sys
import tkinter as tk
from datetime import date, datetime

from budget_tracker.arayuz import Arayuz
from budget_tracker.veri_deposu import VeriDeposu


# Komut satırı seçeneklerini okur, veriyi yükler ve pencereyi açar.
def main():
    ayrac = argparse.ArgumentParser(description="Budget Tracker")
    ayrac.add_argument("--veri", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "veri.json"),
                       help="verilerin tutulduğu JSON dosyası")
    ayrac.add_argument("--bugun", help="bugün sayılacak gün (GG.AA.YYYY)")
    secenek = ayrac.parse_args()
    bugun = date.today()
    if secenek.bugun:
        try:
            bugun = datetime.strptime(secenek.bugun, "%d.%m.%Y").date()
        except ValueError:
            print("--bugun GG.AA.YYYY biçiminde olmalıdır", file=sys.stderr)
            sys.exit(2)
    depo = VeriDeposu(secenek.veri)
    depo.yukle()
    pencere = tk.Tk()
    Arayuz(pencere, depo, bugun)
    pencere.mainloop()


if __name__ == "__main__":
    main()
