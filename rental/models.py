"""models.py - kelas data: Mobil, Sewa, dan PesananSewa."""
from dataclasses import dataclass

from .validasi import ValidasiError, validasi_hari


@dataclass
class Mobil:
    """Satu unit mobil di armada (satu baris tabel)."""
    plat: str     # kunci unik, format 'BE 1234 AB'
    nama: str     # merek + model
    tipe: str     # City Car / MPV / SUV / Sedan / Minibus
    tarif: int    # tarif sewa per hari (Rp)
    biaya: int    # biaya operasional per hari: perawatan, penyusutan (Rp)
    status: str   # Tersedia / Disewa / Servis

    def tersedia(self):
        """True jika mobil boleh disewa sekarang."""
        return self.status == "Tersedia"

    def teks_cari(self):
        """Gabungan plat, nama, tipe, status - dipakai fitur pencarian kata kunci."""
        return f"{self.plat} {self.nama} {self.tipe} {self.status}"


@dataclass
class Sewa:
    """Satu transaksi sewa (bisa berisi lebih dari satu mobil)."""
    id: str
    waktu: str        # waktu mulai sewa, format "YYYY-MM-DD HH:MM"
    pelanggan: str
    plat: str         # daftar plat dipisah ';' (dipakai saat pengembalian)
    mobil: str        # ringkasan, contoh: "Toyota Avanza (BE 2210 EF)"
    hari: int         # lama sewa (hari)
    subtotal: int
    diskon: int       # nominal diskon (Rp)
    total: int
    biaya: int        # total biaya operasional selama sewa
    metode: str
    status: str       # Berjalan / Selesai

    @property
    def laba(self):
        """Laba kotor sewa = total - biaya operasional."""
        return self.total - self.biaya

    def daftar_plat(self):
        """Plat mobil yang terlibat dalam sewa ini."""
        return [p for p in self.plat.split(";") if p]


class PesananSewa:
    """Pesanan sewa yang sedang disusun kasir: beberapa mobil untuk N hari."""

    def __init__(self, hari=1):
        self._item = {}          # plat -> Mobil
        self.hari = validasi_hari(hari)

    def atur_hari(self, hari):
        """Ubah lama sewa; raise ValidasiError bila di luar 1..HARI_MAKS."""
        self.hari = validasi_hari(hari)

    def tambah(self, mobil):
        """Tambah mobil; raise ValidasiError bila tidak tersedia atau sudah ada."""
        if not mobil.tersedia():
            raise ValidasiError(f"{mobil.nama} ({mobil.plat}) tidak tersedia, status: {mobil.status}")
        if mobil.plat in self._item:
            raise ValidasiError(f"{mobil.nama} ({mobil.plat}) sudah ada di pesanan")
        self._item[mobil.plat] = mobil

    def hapus(self, plat):
        """Hapus mobil dari pesanan."""
        self._item.pop(plat, None)

    def kosongkan(self):
        """Kosongkan pesanan."""
        self._item.clear()

    def kosong(self):
        return not self._item

    def daftar(self):
        """List Mobil di pesanan."""
        return list(self._item.values())

    def baris(self):
        """Baris tabel pesanan: (plat, nama, tarif per hari, subtotal)."""
        return [(m.plat, m.nama, m.tarif, m.tarif * self.hari) for m in self._item.values()]

    def subtotal(self):
        """Jumlah tarif semua mobil x lama sewa."""
        return sum(m.tarif for m in self._item.values()) * self.hari

    def biaya_total(self):
        """Total biaya operasional semua mobil selama sewa."""
        return sum(m.biaya for m in self._item.values()) * self.hari

    def hitung(self, diskon_persen=0):
        """Hitung (subtotal, diskon_rupiah, total). Diskon harus 0-100 persen."""
        if not 0 <= diskon_persen <= 100:
            raise ValidasiError("Diskon harus antara 0 sampai 100 persen")
        sub = self.subtotal()
        diskon = sub * diskon_persen // 100
        return sub, diskon, sub - diskon

    def ringkas_mobil(self):
        """Teks ringkas isi pesanan untuk disimpan di riwayat sewa."""
        return "; ".join(f"{m.nama} ({m.plat})" for m in self._item.values())

    def ringkas_plat(self):
        """Plat dipisah ';' untuk disimpan (dipakai saat pengembalian)."""
        return ";".join(self._item)
