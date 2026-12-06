"""validasi.py - aturan validasi input.

Modul ini murni logika (tanpa UI) sehingga mudah diuji dengan unittest.
"""
import re

# Pilihan tetap yang dipakai di seluruh aplikasi
TIPE = ("City Car", "MPV", "SUV", "Sedan", "Minibus")
STATUS = ("Tersedia", "Disewa", "Servis")
STATUS_SEWA = ("Berjalan", "Selesai")
METODE = ("Tunai", "QRIS", "Transfer")
HARI_MAKS = 30  # lama sewa maksimal (hari) dalam satu transaksi


class ValidasiError(ValueError):
    """Error khusus untuk input yang tidak valid.

    Turunan ValueError, jadi `except ValueError` juga menangkapnya.
    """


def ke_int(nilai, nama_field):
    """Ubah `nilai` menjadi int; raise ValidasiError bila bukan angka bulat."""
    try:
        return int(str(nilai).strip())
    except ValueError:
        # `from None` menyembunyikan traceback ValueError bawaan agar pesan bersih
        raise ValidasiError(f"{nama_field} harus berupa angka bulat") from None


def normalisasi_plat(plat):
    """Rapikan plat nomor menjadi format 'BE 1234 AB'.

    Spasi dan huruf kecil diabaikan ('be1234ab' -> 'BE 1234 AB').
    Raise ValidasiError bila kosong atau formatnya bukan plat Indonesia.
    """
    mentah = "".join(str(plat).split()).upper()
    if not mentah:
        raise ValidasiError("Plat nomor wajib diisi")
    cocok = re.fullmatch(r"([A-Z]{1,2})(\d{1,4})([A-Z]{1,3})", mentah)
    if not cocok:
        raise ValidasiError("Plat nomor tidak valid (contoh: BE 1234 AB)")
    return " ".join(cocok.groups())


def validasi_pelanggan(nama):
    """Nama penyewa wajib diisi (maksimal 60 karakter)."""
    nama = " ".join(str(nama).split())
    if not nama:
        raise ValidasiError("Nama penyewa wajib diisi")
    if len(nama) > 60:
        raise ValidasiError("Nama penyewa maksimal 60 karakter")
    return nama


def validasi_hari(hari):
    """Lama sewa harus bilangan bulat 1 sampai HARI_MAKS."""
    hari = ke_int(hari, "Lama sewa")
    if not 1 <= hari <= HARI_MAKS:
        raise ValidasiError(f"Lama sewa harus 1 sampai {HARI_MAKS} hari")
    return hari


def validasi_mobil(plat, nama, tipe, tarif, biaya, status):
    """Validasi satu data mobil dan kembalikan dict yang sudah dibersihkan.

    Aturan: plat & nama wajib diisi, tipe/status harus dikenal,
    tarif/biaya tidak boleh negatif, biaya operasional harian
    tidak boleh melebihi tarif sewa harian.
    """
    plat = normalisasi_plat(plat)
    nama = str(nama).strip()
    if not nama:
        raise ValidasiError("Nama mobil wajib diisi")
    if tipe not in TIPE:
        raise ValidasiError("Tipe mobil tidak valid")
    if status not in STATUS:
        raise ValidasiError("Status mobil tidak valid")

    tarif = ke_int(tarif, "Tarif per hari")
    biaya = ke_int(biaya, "Biaya operasional")
    if tarif < 0:
        raise ValidasiError("Tarif tidak boleh negatif")
    if biaya < 0:
        raise ValidasiError("Biaya operasional tidak boleh negatif")
    if biaya > tarif:
        raise ValidasiError("Biaya operasional tidak boleh melebihi tarif sewa")

    return {"plat": plat, "nama": nama, "tipe": tipe,
            "tarif": tarif, "biaya": biaya, "status": status}
