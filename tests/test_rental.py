"""Unit test (unittest) untuk logika rental mobil - tanpa UI.

Jalankan dari folder proyek:  python -m unittest discover -s tests -v
"""
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from rental.algoritma import binary_search, cari_linear, merge_sort  # noqa: E402
from rental.models import PesananSewa  # noqa: E402
from rental.services import RentalService, hitung_total  # noqa: E402
from rental.storage import Storage  # noqa: E402
from rental.validasi import ValidasiError, normalisasi_plat, validasi_mobil  # noqa: E402
from rental.web import AplikasiWeb  # noqa: E402


class TestAlgoritma(unittest.TestCase):
    """Pengujian sorting & searching, terpisah dari UI."""

    def test_merge_sort_naik_dan_turun(self):
        self.assertEqual(merge_sort([5, 2, 9, 1]), [1, 2, 5, 9])
        self.assertEqual(merge_sort([5, 2, 9, 1], reverse=True), [9, 5, 2, 1])

    def test_merge_sort_stabil_dan_key(self):
        data = [("b", 1), ("a", 1), ("c", 0)]
        self.assertEqual(merge_sort(data, key=lambda x: x[1]),
                         [("c", 0), ("b", 1), ("a", 1)])

    def test_binary_search(self):
        data = [1, 3, 5, 7, 9]
        self.assertEqual(binary_search(data, 7), 3)
        self.assertEqual(binary_search(data, 4), -1)

    def test_cari_linear_tidak_peka_huruf(self):
        data = ["Toyota Avanza", "Honda Brio", "toyota agya"]
        self.assertEqual(cari_linear(data, "TOYOTA", lambda x: x),
                         ["Toyota Avanza", "toyota agya"])


class TestLayanan(unittest.TestCase):
    """Pengujian pengolahan data: validasi, filter, sewa, pengembalian, penyimpanan."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.service = RentalService(Storage(self.tmp.name))

    def tearDown(self):
        self.tmp.cleanup()

    def pesanan(self, *plat, hari=1):
        p = PesananSewa(hari)
        for x in plat:
            p.tambah(self.service.cari_plat(x))
        return p

    def test_validasi_tarif_negatif_raise(self):
        with self.assertRaises(ValidasiError):
            validasi_mobil("BE 1 AB", "Tes", "MPV", -1000, 0, "Tersedia")

    def test_validasi_plat_dan_normalisasi(self):
        self.assertEqual(normalisasi_plat("be1234ab"), "BE 1234 AB")
        with self.assertRaises(ValidasiError):
            normalisasi_plat("1234 ABC")
        with self.assertRaises(ValidasiError):
            normalisasi_plat("")

    def test_filter_dengan_kwargs(self):
        hasil = self.service.filter_mobil(kata="toyota", tipe="MPV", tarif_maks=400000)
        self.assertTrue(hasil)
        self.assertTrue(all(m.tipe == "MPV" and m.tarif <= 400000 for m in hasil))
        with self.assertRaises(ValidasiError):
            self.service.filter_mobil(warna="merah")

    def test_hitung_total_args(self):
        self.assertEqual(hitung_total(1000, 2500, 500), 4000)
        self.assertEqual(hitung_total(), 0)

    def test_cari_plat_binary_search(self):
        self.assertEqual(self.service.cari_plat("be2210ef").nama, "Toyota Avanza")
        self.assertIsNone(self.service.cari_plat("TIDAK ADA"))

    def test_pesanan_mobil_servis_ditolak(self):
        with self.assertRaises(ValidasiError):
            self.pesanan("BE 4133 QR")  # CR-V berstatus Servis

    def test_pesanan_hari_di_luar_batas(self):
        with self.assertRaises(ValidasiError):
            PesananSewa(0)
        with self.assertRaises(ValidasiError):
            PesananSewa(31)

    def test_sewakan_total_kembalian_dan_status(self):
        p = self.pesanan("BE 2210 EF", hari=3)  # 3 x 350.000 = 1.050.000
        sewa, kembali = self.service.sewakan(p, "Budi", "Tunai", diskon_persen=10, uang=1000000)
        self.assertEqual(sewa.total, 945000)
        self.assertEqual(kembali, 55000)
        self.assertEqual(sewa.laba, 945000 - 3 * 130000)
        self.assertEqual(self.service.cari_plat("BE 2210 EF").status, "Disewa")
        self.assertEqual(self.service.ringkasan_total()["pendapatan"], 945000)

    def test_sewa_uang_kurang_dan_nama_kosong_raise(self):
        with self.assertRaises(ValidasiError):
            self.service.sewakan(self.pesanan("BE 1021 AB"), "Sari", "Tunai", uang=1000)
        with self.assertRaises(ValidasiError):
            self.service.sewakan(self.pesanan("BE 1021 AB"), "  ", "QRIS")

    def test_mobil_disewa_tidak_bisa_disewa_atau_dihapus(self):
        self.service.sewakan(self.pesanan("BE 1135 CD"), "Andi", "QRIS")
        with self.assertRaises(ValidasiError):
            self.pesanan("BE 1135 CD")
        with self.assertRaises(ValidasiError):
            self.service.hapus_mobil("BE 1135 CD")

    def test_kembalikan_membebaskan_mobil(self):
        sewa, _ = self.service.sewakan(self.pesanan("BE 2318 GH", "BE 2456 IJ", hari=2), "Dewi", "Transfer")
        self.service.kembalikan(sewa.id)
        self.assertEqual(sewa.status, "Selesai")
        self.assertTrue(self.service.cari_plat("BE 2318 GH").tersedia())
        self.assertTrue(self.service.cari_plat("BE 2456 IJ").tersedia())
        with self.assertRaises(ValidasiError):
            self.service.kembalikan(sewa.id)  # sudah dikembalikan

    def test_data_tersimpan_permanen(self):
        sewa, _ = self.service.sewakan(self.pesanan("BE 1021 AB"), "Rina", "QRIS")
        self.service.kembalikan(sewa.id)
        baru = RentalService(Storage(self.tmp.name))  # simulasi buka aplikasi lagi
        self.assertEqual(len(baru.sewa), 1)
        self.assertEqual(baru.sewa[0].status, "Selesai")
        self.assertTrue(baru.cari_plat("BE 1021 AB").tersedia())

    def test_daftar_mobil_terurut_tarif(self):
        naik = [m.tarif for m in self.service.daftar_mobil(urut="tarif")]
        turun = [m.tarif for m in self.service.daftar_mobil(urut="tarif", terbalik=True)]
        self.assertEqual(naik, sorted(naik))
        self.assertEqual(turun, sorted(naik, reverse=True))
        with self.assertRaises(ValidasiError):
            self.service.daftar_mobil(urut="password")

    def test_ringkasan_harian_dan_armada(self):
        self.service.sewakan(self.pesanan("BE 1021 AB", hari=2), "A", "QRIS")  # 500.000
        self.service.sewakan(self.pesanan("BE 1135 CD", hari=1), "B", "QRIS")  # 275.000
        harian = self.service.ringkasan_harian()
        self.assertEqual(len(harian), 1)
        self.assertEqual(harian[0][1:3], (2, 775000))
        self.assertEqual(self.service.ringkasan_armada()["disewa"], 2)

    def test_file_rusak_tidak_crash(self):
        with tempfile.TemporaryDirectory() as folder:
            with open(os.path.join(folder, "mobil.csv"), "w", encoding="utf-8") as f:
                f.write("plat,nama,tipe,tarif,biaya,status\nBE 1 AB,Tes,MPV,abc,1,Tersedia\n")
            service = RentalService(Storage(folder))
            self.assertTrue(service.peringatan)   # ada peringatan baris rusak
            self.assertTrue(service.armada)       # jatuh ke data awal, tidak kosong


class TestApiWeb(unittest.TestCase):
    """Uji lapisan HTTP (server standar) memakai request sungguhan ke port lokal acak."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.app = AplikasiWeb(RentalService(Storage(cls.tmp.name)), port=0)
        threading.Thread(target=cls.app.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.app.server.shutdown()
        cls.app.server.server_close()
        cls.tmp.cleanup()

    def panggil(self, jalur, metode="GET", body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.app.url + jalur, data=data, method=metode,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req) as res:
                return res.status, res.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()

    def test_halaman_utama_dan_path_traversal(self):
        status, isi = self.panggil("/")
        self.assertEqual(status, 200)
        self.assertIn(b"UniRental", isi)
        self.assertEqual(self.panggil("/..%2Fmain.py")[0], 404)

    def test_mobil_urut_dan_validasi(self):
        status, isi = self.panggil("/api/mobil?urut=tarif&arah=desc")
        tarif = [m["tarif"] for m in json.loads(isi)["mobil"]]
        self.assertEqual(status, 200)
        self.assertEqual(tarif, sorted(tarif, reverse=True))
        status, isi = self.panggil("/api/mobil", "POST", dict(
            plat="BE 9 ZZ", nama="Tes", tipe="MPV", tarif="-5", biaya="1", status="Tersedia"))
        self.assertEqual(status, 400)
        self.assertIn("negatif", json.loads(isi)["error"])

    def test_sewa_dan_kembali_lewat_api(self):
        status, isi = self.panggil("/api/sewa", "POST", dict(
            plat=["BE 2318 GH"], hari=2, pelanggan="Tono", metode="Tunai", diskon=0, uang=700000))
        hasil = json.loads(isi)
        self.assertEqual(status, 200)
        self.assertEqual(hasil["sewa"]["total"], 660000)
        self.assertEqual(hasil["kembalian"], 40000)
        # mobil yang sama tidak bisa disewa dua kali
        status, _ = self.panggil("/api/sewa", "POST", dict(
            plat=["BE 2318 GH"], hari=1, pelanggan="Lain", metode="QRIS"))
        self.assertEqual(status, 400)
        status, _ = self.panggil("/api/kembali/" + hasil["sewa"]["id"], "POST")
        self.assertEqual(status, 200)
        status, _ = self.panggil("/api/sewa", "POST", dict(plat=[], hari=1, pelanggan="X", metode="QRIS"))
        self.assertEqual(status, 400)


if __name__ == "__main__":
    unittest.main()
