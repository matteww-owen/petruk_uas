"""services.py - logika bisnis rental mobil (tanpa UI).

Berisi class RentalService (kelola armada, sewa, pengembalian, laporan) dan fungsi bantu.
"""
from datetime import datetime, timedelta

from .algoritma import binary_search, cari_linear, kunci_urut, merge_sort
from .models import Mobil, Sewa
from .validasi import (METODE, ValidasiError, normalisasi_plat, validasi_mobil,
                       validasi_pelanggan)


def rupiah(angka):
    """Format angka menjadi 'Rp 350.000'."""
    return "Rp " + f"{int(angka):,}".replace(",", ".")


def hitung_total(*angka):
    """Jumlahkan sejumlah angka (memakai *args), misal total pendapatan."""
    total = 0
    for a in angka:
        total += a
    return total


# Aturan filter mobil: nama kriteria -> fungsi lambda (mobil, nilai) -> bool
ATURAN_FILTER = {
    "tipe": lambda m, v: m.tipe == v,
    "status": lambda m, v: m.status == v,
    "tarif_min": lambda m, v: m.tarif >= v,
    "tarif_maks": lambda m, v: m.tarif <= v,
}

# Kolom yang boleh dipakai untuk pengurutan (mencegah akses atribut sembarangan)
KOLOM_URUT_MOBIL = ("plat", "nama", "tipe", "tarif", "biaya", "status")
KOLOM_URUT_SEWA = ("id", "waktu", "pelanggan", "mobil", "hari", "total", "status")


def urutkan_objek(data, kolom, terbalik, kolom_boleh):
    """Urutkan list objek menurut atribut `kolom` memakai merge_sort buatan sendiri.

    Raise ValidasiError bila `kolom` tidak termasuk `kolom_boleh`.
    """
    if kolom not in kolom_boleh:
        raise ValidasiError(f"Kolom urut tidak dikenal: {kolom}")
    return merge_sort(data, key=lambda o: kunci_urut(getattr(o, kolom)), reverse=terbalik)


class RentalService:
    """Mengelola armada, sewa, pengembalian, dan laporan; menyimpan lewat `storage`."""

    def __init__(self, storage):
        self.storage = storage
        self.armada = storage.muat_mobil()
        self.sewa = storage.muat_sewa()
        self._indeks_plat = None  # cache list mobil terurut plat untuk binary search

    @property
    def peringatan(self):
        """Pesan masalah file yang terjadi saat data dimuat."""
        return self.storage.peringatan

    # ---------------- armada ----------------
    def _simpan_mobil(self):
        """Simpan armada ke file dan buang cache indeks plat."""
        self._indeks_plat = None
        self.storage.simpan_mobil(self.armada)

    def cari_plat(self, plat):
        """Cari satu mobil berdasarkan plat persis (binary search). None bila tidak ada."""
        if self._indeks_plat is None:
            self._indeks_plat = merge_sort(self.armada, key=lambda m: m.plat)
        try:
            plat = normalisasi_plat(plat)
        except ValidasiError:
            return None  # plat tidak valid pasti tidak ada di armada
        pos = binary_search(self._indeks_plat, plat, key=lambda m: m.plat)
        return self._indeks_plat[pos] if pos >= 0 else None

    def tambah_mobil(self, **data):
        """Tambah mobil baru. `data` = plat, nama, tipe, tarif, biaya, status."""
        bersih = validasi_mobil(**data)
        if bersih["status"] == "Disewa":
            raise ValidasiError("Status Disewa hanya bisa lewat transaksi sewa")
        if self.cari_plat(bersih["plat"]):
            raise ValidasiError(f"Plat {bersih['plat']} sudah terdaftar")
        self.armada.append(Mobil(**bersih))
        self._simpan_mobil()

    def ubah_mobil(self, plat_lama, **data):
        """Ubah mobil dengan plat `plat_lama`."""
        mobil = self.cari_plat(plat_lama)
        if mobil is None:
            raise ValidasiError("Mobil tidak ditemukan")
        bersih = validasi_mobil(**data)
        if mobil.status == "Disewa":
            if bersih["status"] != "Disewa":
                raise ValidasiError("Mobil sedang disewa, selesaikan lewat pengembalian")
            if bersih["plat"] != mobil.plat:
                raise ValidasiError("Plat mobil yang sedang disewa tidak bisa diubah")
        elif bersih["status"] == "Disewa":
            raise ValidasiError("Status Disewa hanya bisa lewat transaksi sewa")
        if bersih["plat"] != mobil.plat and self.cari_plat(bersih["plat"]):
            raise ValidasiError(f"Plat {bersih['plat']} sudah terdaftar")
        for nama_field, nilai in bersih.items():
            setattr(mobil, nama_field, nilai)
        self._simpan_mobil()

    def hapus_mobil(self, plat):
        """Hapus mobil berdasarkan plat (tidak boleh bila sedang disewa)."""
        mobil = self.cari_plat(plat)
        if mobil is None:
            raise ValidasiError("Mobil tidak ditemukan")
        if mobil.status == "Disewa":
            raise ValidasiError("Mobil sedang disewa, tidak bisa dihapus")
        self.armada.remove(mobil)
        self._simpan_mobil()

    def filter_mobil(self, **kriteria):
        """Cari & saring mobil memakai **kwargs.

        Kriteria: kata (pencarian kata kunci), tipe, status, tarif_min,
        tarif_maks. Nilai None/"" diabaikan.
        """
        hasil = list(self.armada)
        kata = kriteria.pop("kata", "")
        hasil = cari_linear(hasil, kata or "", lambda m: m.teks_cari())
        for nama, nilai in kriteria.items():
            if nilai is None or nilai == "":
                continue
            if nama not in ATURAN_FILTER:
                raise ValidasiError(f"Filter tidak dikenal: {nama}")
            aturan = ATURAN_FILTER[nama]
            hasil = [m for m in hasil if aturan(m, nilai)]
        return hasil

    def daftar_mobil(self, urut=None, terbalik=False, **kriteria):
        """Mobil hasil filter (`**kriteria`), lalu diurutkan menurut kolom `urut`."""
        hasil = self.filter_mobil(**kriteria)
        if urut:
            hasil = urutkan_objek(hasil, urut, terbalik, KOLOM_URUT_MOBIL)
        return hasil

    def tidak_tersedia(self):
        """Daftar mobil yang sedang disewa atau servis."""
        return [m for m in self.armada if not m.tersedia()]

    def ringkasan_armada(self):
        """Hitung jumlah mobil per status: dict total, tersedia, disewa, servis."""
        hitung = {"total": len(self.armada), "tersedia": 0, "disewa": 0, "servis": 0}
        for m in self.armada:
            hitung[m.status.lower()] += 1
        return hitung

    # ---------------- sewa ----------------
    def _id_baru(self):
        """Buat ID sewa berikutnya, misal SWA-0007."""
        nomor = 0
        for s in self.sewa:
            try:
                nomor = max(nomor, int(s.id.split("-")[1]))
            except (IndexError, ValueError):
                continue  # ID tidak sesuai format: abaikan
        return f"SWA-{nomor + 1:04d}"

    def sewakan(self, pesanan, pelanggan, metode, diskon_persen=0, uang=0):
        """Proses sewa: validasi, ubah status mobil jadi Disewa, simpan transaksi.

        Returns:
            (Sewa, kembalian)
        Raises:
            ValidasiError bila nama penyewa kosong, pesanan kosong, metode salah,
            mobil tidak tersedia, atau uang tunai kurang dari total.
        """
        pelanggan = validasi_pelanggan(pelanggan)
        if pesanan.kosong():
            raise ValidasiError("Pesanan masih kosong, pilih minimal satu mobil")
        if metode not in METODE:
            raise ValidasiError("Metode pembayaran tidak valid")
        sub, diskon, total = pesanan.hitung(diskon_persen)
        if metode == "Tunai" and uang < total:
            raise ValidasiError("Uang diterima kurang dari total")
        for mobil in pesanan.daftar():
            if self.cari_plat(mobil.plat) is not mobil:
                raise ValidasiError(f"Mobil {mobil.nama} sudah tidak ada di armada")
            if not mobil.tersedia():
                raise ValidasiError(f"{mobil.nama} ({mobil.plat}) tidak tersedia")

        for mobil in pesanan.daftar():
            mobil.status = "Disewa"
        sewa = Sewa(id=self._id_baru(),
                    waktu=datetime.now().strftime("%Y-%m-%d %H:%M"),
                    pelanggan=pelanggan, plat=pesanan.ringkas_plat(),
                    mobil=pesanan.ringkas_mobil(), hari=pesanan.hari,
                    subtotal=sub, diskon=diskon, total=total,
                    biaya=pesanan.biaya_total(), metode=metode, status="Berjalan")
        self.sewa.append(sewa)
        self._simpan_mobil()
        self.storage.simpan_sewa(sewa)
        return sewa, (uang - total if metode == "Tunai" else 0)

    def kembalikan(self, id_sewa):
        """Selesaikan sewa: mobil kembali Tersedia, status sewa jadi Selesai."""
        sewa = self.ambil_sewa(id_sewa)
        if sewa is None:
            raise ValidasiError("Data sewa tidak ditemukan")
        if sewa.status == "Selesai":
            raise ValidasiError("Sewa ini sudah dikembalikan")
        for plat in sewa.daftar_plat():
            mobil = self.cari_plat(plat)
            if mobil is not None and mobil.status == "Disewa":
                mobil.status = "Tersedia"
        sewa.status = "Selesai"
        self._simpan_mobil()
        self.storage.simpan_semua_sewa(self.sewa)
        return sewa

    def cari_sewa(self, kata):
        """Cari sewa berdasarkan kata kunci (ID, waktu, penyewa, mobil, metode, status)."""
        return cari_linear(self.sewa, kata,
                           lambda s: f"{s.id} {s.waktu} {s.pelanggan} {s.mobil} {s.metode} {s.status}")

    def daftar_sewa(self, kata="", urut="waktu", terbalik=True):
        """Sewa hasil pencarian kata kunci, diurutkan (default: terbaru dulu)."""
        return urutkan_objek(self.cari_sewa(kata), urut, terbalik, KOLOM_URUT_SEWA)

    def ambil_sewa(self, id_sewa):
        """Satu sewa berdasarkan ID, atau None."""
        return next((s for s in self.sewa if s.id == id_sewa), None)

    # ---------------- laporan ----------------
    def ringkasan_harian(self):
        """Rekap per tanggal: (tanggal, jumlah_sewa, pendapatan, biaya, laba), terbaru dulu."""
        per_hari = {}
        for s in self.sewa:
            r = per_hari.setdefault(s.waktu[:10], [0, 0, 0])
            r[0] += 1
            r[1] += s.total
            r[2] += s.biaya
        baris = [(tgl, n, pend, biaya, pend - biaya) for tgl, (n, pend, biaya) in per_hari.items()]
        return merge_sort(baris, key=lambda r: r[0], reverse=True)

    def ringkasan_total(self):
        """Total keseluruhan: dict jumlah, pendapatan, biaya, laba, berjalan."""
        pendapatan = hitung_total(*(s.total for s in self.sewa))
        biaya = hitung_total(*(s.biaya for s in self.sewa))
        return {"jumlah": len(self.sewa), "pendapatan": pendapatan, "biaya": biaya,
                "laba": pendapatan - biaya,
                "berjalan": sum(1 for s in self.sewa if s.status == "Berjalan")}


def nota_teks(sewa, uang=0, kembalian=0):
    """Susun teks nota sewa untuk ditampilkan/dicetak."""
    garis = "-" * 36

    def kv(label, nilai):
        return f"{label:<13}: {nilai}"

    try:
        mulai = datetime.strptime(sewa.waktu, "%Y-%m-%d %H:%M")
        kembali = (mulai + timedelta(days=sewa.hari)).strftime("%Y-%m-%d %H:%M")
    except ValueError:  # waktu di file rusak/format lain
        kembali = "-"
    baris = ["      UNIRENTAL MOBIL", "     Rental Mobil Harian", garis,
             f"{sewa.id}  {sewa.waktu}", kv("Penyewa", sewa.pelanggan), garis]
    baris += [f"- {m}" for m in sewa.mobil.split("; ")]
    baris += [garis, kv("Lama sewa", f"{sewa.hari} hari"), kv("Batas kembali", kembali),
              kv("Status", sewa.status), garis, kv("Subtotal", rupiah(sewa.subtotal))]
    if sewa.diskon:
        baris.append(kv("Diskon", "-" + rupiah(sewa.diskon)))
    baris.append(kv("TOTAL", rupiah(sewa.total)))
    baris.append(kv("Metode", sewa.metode))
    if sewa.metode == "Tunai" and uang:
        baris += [kv("Tunai", rupiah(uang)), kv("Kembalian", rupiah(kembalian))]
    baris += [garis, "  Terima kasih, selamat berkendara!"]
    return "\n".join(baris)
