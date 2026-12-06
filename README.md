<<<<<<< HEAD
# UniRental Mobil (Python + HTML/CSS/JS)

Aplikasi kasir untuk usaha **rental mobil harian**. Dikembangkan dari proyek `dimsum_kasir`
(UAS Pemrograman Terstruktur, SIF625204) dengan arsitektur yang sama, domain bisnis diganti.
Semua logika berjalan di **Python**; tampilan memakai **HTML/CSS/JS** yang dilayani server lokal `http.server`
(library standar, tanpa instalasi). Desain 3 kolom (sidebar, daftar mobil, panel pesanan sewa).
Sidebar bisa diciutkan menjadi mode ikon. Palet biru: `#0B2A4A`, `#1A5F9E`, `#4A90C8`, `#B9CFE3`, `#E8F0F7`.

## Menjalankan
```
python main.py                              # browser terbuka di http://127.0.0.1:8000
python -m unittest discover -s tests -v     # unit test (22 test)
```
Butuh Python 3.9+. Data tersimpan di folder `data/` (`mobil.csv`, `sewa.csv`), dibuat otomatis saat pertama jalan.

## Fitur
- **Sewa**: pilih satu atau beberapa mobil, isi nama penyewa, atur lama sewa (1-30 hari), diskon, metode bayar, cetak nota.
- **Armada**: tambah/ubah/hapus mobil, cari, filter tipe, urutkan kolom. Status mobil: Tersedia, Disewa, Servis.
- **Riwayat**: daftar sewa, cari, urutkan, lihat nota, tombol **Kembalikan** (mobil kembali Tersedia).
- **Laporan**: pendapatan, biaya operasional, laba kotor, sewa berjalan, armada tersedia, grafik 7 hari, rekap harian.

## Struktur
| Berkas | Isi |
|---|---|
| `main.py` | titik masuk |
| `rental/web.py` | class `PenangananRequest` (rute JSON API + berkas statis) dan `AplikasiWeb` |
| `rental/services.py` | class `RentalService` (armada, sewa, pengembalian, laporan), `hitung_total(*args)`, `ATURAN_FILTER` (lambda + `**kwargs`) |
| `rental/storage.py` | class `Storage` - baca/tulis CSV dengan `with open()` mode r/w/a/x |
| `rental/models.py` | `Mobil`, `Sewa`, `PesananSewa` |
| `rental/algoritma.py` | merge sort, binary search, pencarian linear (buatan sendiri, tidak berubah dari proyek dimsum) |
| `rental/validasi.py` | validasi input (plat, tarif, lama sewa), `raise ValidasiError` |
| `static/` | `index.html`, `styles.css`, `app.js` (tampilan) |
| `tests/test_rental.py` | 22 test (3 class) |

## Alur
Browser (JS) -> `fetch('/api/...')` -> `web.py` -> `RentalService` -> `Storage` (CSV).
Sorting, searching, validasi, dan perhitungan biaya sewa dilakukan di Python; JS hanya menampilkan.

Status mobil hanya berubah lewat dua method: `sewakan()` (Tersedia -> Disewa) dan `kembalikan()` (Disewa -> Tersedia).
Mobil yang sedang disewa tidak bisa disewa lagi, dihapus, atau diubah plat/statusnya secara manual.

## Pemetaan dari proyek dimsum
| Dimsum Mentai | Rental Mobil |
|---|---|
| `Produk` (sku, nama, kategori, harga, hpp, stok) | `Mobil` (plat, nama, tipe, tarif per hari, biaya operasional per hari, status) |
| `Keranjang` (qty per produk) | `PesananSewa` (beberapa mobil x lama sewa dalam hari) |
| `Transaksi` (items, subtotal, diskon, total, hpp, metode) | `Sewa` (penyewa, plat, mobil, hari, subtotal, diskon, total, biaya, metode, status) |
| `TokoService.checkout()` mengurangi stok | `RentalService.sewakan()` mengubah status mobil jadi Disewa |
| (tidak ada) | `RentalService.kembalikan()` menyelesaikan sewa |
| Stok menipis | Mobil tidak tersedia (disewa/servis) |
| HPP / laba kotor | Biaya operasional / laba kotor |

## Pemetaan ke rubrik
- **UI & data**: sidebar menu, tombol, tabel data, kartu mobil dengan ilustrasi per tipe, baris biru muda untuk mobil tidak tersedia, laporan.
- **Sorting & searching**: klik judul kolom -> `merge_sort` (Python); kotak cari -> `cari_linear`; cari plat -> `binary_search`.
- **File handling**: `storage.py` (r/w/a/x); `*args` di `hitung_total`, `**kwargs` + `lambda` di `filter_mobil`.
- **Modularitas**: 6 modul dalam package `rental`, >2 class utama.
- **Error handling**: `try/except` (`FileNotFoundError`, `ValueError`, `csv.Error`) di storage dan server; `raise ValidasiError` di validasi; `assert` di `merge_sort`.

## Tabel refactoring (untuk laporan)
| No | Sebelum | Sesudah | Manfaat |
|---|---|---|---|
| 1 | Pengurutan tiap kolom ditulis terpisah | Satu `merge_sort(data, key, reverse)` generik di `algoritma.py` | Satu algoritma O(n log n), stabil, dipakai semua tabel, mudah diuji |
| 2 | Cari mobil per plat dengan loop linear O(n) tiap kali | `binary_search` pada indeks plat terurut yang di-cache di `RentalService` | Pencarian plat O(log n); cache dibuang saat data berubah |
| 3 | Validasi input tersebar di form | Dipusatkan di `validasi.py` (`validasi_mobil`, `normalisasi_plat`, `validasi_hari`) | Tampilan tidak perlu tahu aturan; bisa diuji tanpa UI |
| 4 | Logika saring + urut ada di handler HTTP | Dipindah ke `RentalService.daftar_mobil` / `daftar_sewa` | Handler tipis; logika bisa diuji tanpa server |
| 5 | Filter mobil berupa deretan `if` | Dict `ATURAN_FILTER` berisi `lambda` + `**kwargs` | Menambah filter cukup satu baris |
| 6 | Status mobil diubah langsung di banyak tempat | Hanya lewat `sewakan()` dan `kembalikan()` | Satu sumber kebenaran, status tidak bisa tidak sinkron dengan riwayat sewa |
=======
# petruk_uas
>>>>>>> b98b3b4697d714eee09fa7549e7e5ce4da3ccef0
