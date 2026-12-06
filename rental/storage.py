"""storage.py - penyimpanan data permanen ke file CSV.

Semua operasi file memakai context manager `with open(...)`.
Mode yang dipakai:
  'r' = membaca mobil/sewa,          'w' = menulis ulang mobil (dan sewa saat pengembalian),
  'a' = menambah sewa baru,          'x' = membuat file sewa baru (gagal bila sudah ada).
"""
import csv
import os

from .models import Mobil, Sewa
from .validasi import STATUS, STATUS_SEWA

KOLOM_MOBIL = ["plat", "nama", "tipe", "tarif", "biaya", "status"]
KOLOM_SEWA = ["id", "waktu", "pelanggan", "plat", "mobil", "hari", "subtotal",
              "diskon", "total", "biaya", "metode", "status"]

# Data awal (dipakai saat mobil.csv belum ada atau rusak total)
MOBIL_AWAL = [
    dict(plat="BE 1021 AB", nama="Toyota Agya", tipe="City Car", tarif=250000, biaya=90000, status="Tersedia"),
    dict(plat="BE 1135 CD", nama="Honda Brio", tipe="City Car", tarif=275000, biaya=100000, status="Tersedia"),
    dict(plat="BE 2210 EF", nama="Toyota Avanza", tipe="MPV", tarif=350000, biaya=130000, status="Tersedia"),
    dict(plat="BE 2318 GH", nama="Daihatsu Xenia", tipe="MPV", tarif=330000, biaya=120000, status="Tersedia"),
    dict(plat="BE 2456 IJ", nama="Mitsubishi Xpander", tipe="MPV", tarif=400000, biaya=150000, status="Tersedia"),
    dict(plat="BE 2589 KL", nama="Suzuki Ertiga", tipe="MPV", tarif=360000, biaya=135000, status="Tersedia"),
    dict(plat="BE 3107 MN", nama="Toyota Innova Reborn", tipe="MPV", tarif=550000, biaya=220000, status="Tersedia"),
    dict(plat="BE 4021 OP", nama="Toyota Fortuner", tipe="SUV", tarif=900000, biaya=380000, status="Tersedia"),
    dict(plat="BE 4133 QR", nama="Honda CR-V", tipe="SUV", tarif=850000, biaya=350000, status="Servis"),
    dict(plat="BE 5012 ST", nama="Toyota Camry", tipe="Sedan", tarif=1000000, biaya=420000, status="Tersedia"),
    dict(plat="BE 6001 UV", nama="Toyota Hiace Commuter", tipe="Minibus", tarif=950000, biaya=400000, status="Tersedia"),
    dict(plat="BE 6044 WX", nama="Isuzu Elf Long", tipe="Minibus", tarif=1100000, biaya=480000, status="Tersedia"),
]


class Storage:
    """Membaca & menulis data mobil dan sewa ke folder `folder`."""

    def __init__(self, folder="data"):
        os.makedirs(folder, exist_ok=True)
        self.file_mobil = os.path.join(folder, "mobil.csv")
        self.file_sewa = os.path.join(folder, "sewa.csv")
        # Pesan masalah file (hilang/rusak) yang bisa ditampilkan UI sebagai peringatan
        self.peringatan = []
        # Catatan biasa (bukan masalah), mis. file dibuat otomatis saat pertama dijalankan
        self.info = []

    # ---------------- mobil ----------------
    def simpan_mobil(self, daftar):
        """Tulis ulang seluruh armada ke mobil.csv (mode 'w')."""
        with open(self.file_mobil, "w", newline="", encoding="utf-8") as f:
            penulis = csv.DictWriter(f, fieldnames=KOLOM_MOBIL)
            penulis.writeheader()
            for m in daftar:
                penulis.writerow({k: getattr(m, k) for k in KOLOM_MOBIL})

    def muat_mobil(self):
        """Baca mobil.csv (mode 'r') dan kembalikan list Mobil.

        - File hilang  -> dibuat dari MOBIL_AWAL (FileNotFoundError ditangani).
        - Baris rusak  -> dilewati dan dicatat di `peringatan` (ValueError/KeyError).
        - File rusak total -> memakai data awal agar aplikasi tidak crash.
        """
        hasil, rusak = [], 0
        try:
            with open(self.file_mobil, "r", newline="", encoding="utf-8") as f:
                for no, baris in enumerate(csv.DictReader(f), start=2):
                    try:
                        if baris["status"] not in STATUS:
                            raise ValueError("status tidak dikenal")
                        hasil.append(Mobil(
                            plat=baris["plat"], nama=baris["nama"], tipe=baris["tipe"],
                            tarif=int(baris["tarif"]), biaya=int(baris["biaya"]),
                            status=baris["status"]))
                    except (KeyError, ValueError, TypeError):
                        rusak += 1
                        self.peringatan.append(f"mobil.csv baris {no} rusak, dilewati")
        except FileNotFoundError:
            self.info.append("mobil.csv tidak ditemukan, dibuat dari data awal")
            hasil = [Mobil(**m) for m in MOBIL_AWAL]
            self.simpan_mobil(hasil)
            return hasil
        except (ValueError, csv.Error):  # termasuk UnicodeDecodeError
            self.peringatan.append("mobil.csv tidak bisa dibaca, memakai data awal")
            return [Mobil(**m) for m in MOBIL_AWAL]

        if not hasil and rusak:  # semua baris rusak -> jangan biarkan armada kosong
            self.peringatan.append("Tidak ada mobil valid, memakai data awal")
            hasil = [Mobil(**m) for m in MOBIL_AWAL]
        return hasil

    # ---------------- sewa ----------------
    @staticmethod
    def _baris_sewa(s):
        return [s.id, s.waktu, s.pelanggan, s.plat, s.mobil, s.hari, s.subtotal,
                s.diskon, s.total, s.biaya, s.metode, s.status]

    def _pastikan_file_sewa(self):
        """Buat sewa.csv + header bila belum ada (mode 'x')."""
        try:
            with open(self.file_sewa, "x", newline="", encoding="utf-8") as f:
                csv.writer(f).writerow(KOLOM_SEWA)
        except FileExistsError:
            pass  # sudah ada: tidak perlu dibuat lagi

    def simpan_sewa(self, sewa):
        """Tambahkan satu sewa baru di akhir file (mode 'a')."""
        self._pastikan_file_sewa()
        with open(self.file_sewa, "a", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(self._baris_sewa(sewa))

    def simpan_semua_sewa(self, daftar):
        """Tulis ulang seluruh riwayat sewa (mode 'w'); dipakai saat status berubah."""
        with open(self.file_sewa, "w", newline="", encoding="utf-8") as f:
            penulis = csv.writer(f)
            penulis.writerow(KOLOM_SEWA)
            for s in daftar:
                penulis.writerow(self._baris_sewa(s))

    def muat_sewa(self):
        """Baca sewa.csv (mode 'r'); baris rusak dilewati."""
        hasil = []
        try:
            with open(self.file_sewa, "r", newline="", encoding="utf-8") as f:
                for no, b in enumerate(csv.DictReader(f), start=2):
                    try:
                        if b["status"] not in STATUS_SEWA:
                            raise ValueError("status sewa tidak dikenal")
                        hasil.append(Sewa(
                            id=b["id"], waktu=b["waktu"], pelanggan=b["pelanggan"],
                            plat=b["plat"], mobil=b["mobil"], hari=int(b["hari"]),
                            subtotal=int(b["subtotal"]), diskon=int(b["diskon"]),
                            total=int(b["total"]), biaya=int(b["biaya"]),
                            metode=b["metode"], status=b["status"]))
                    except (KeyError, ValueError, TypeError):
                        self.peringatan.append(f"sewa.csv baris {no} rusak, dilewati")
        except FileNotFoundError:
            self._pastikan_file_sewa()
        except (ValueError, csv.Error):
            self.peringatan.append("sewa.csv tidak bisa dibaca, riwayat dikosongkan")
            return []
        return hasil
