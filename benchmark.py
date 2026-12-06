"""benchmark.py - pembuktian optimasi algoritma UniRental Mobil.

Membandingkan algoritma yang dipakai aplikasi (merge_sort, binary_search)
dengan pembanding sederhana (bubble sort, pencarian linear) pada data acak yang sama.
Hasil kedua algoritma dicek identik sebelum waktunya diukur; angka waktu adalah
waktu tercepat dari beberapa kali ulang. Jalankan:  python benchmark.py
"""
import math
import platform
import random
import string
import time

from rental.algoritma import binary_search, merge_sort

ULANG = 3
SEED = 42


def bubble_sort(data):
    """Pembanding: bubble sort O(n^2)."""
    a = list(data)
    for i in range(len(a) - 1):
        for j in range(len(a) - 1 - i):
            if a[j] > a[j + 1]:
                a[j], a[j + 1] = a[j + 1], a[j]
    return a


def cari_linear_plat(data, target):
    """Pembanding: pencarian linear O(n) mengembalikan indeks atau -1."""
    for i, x in enumerate(data):
        if x == target:
            return i
    return -1


def plat_acak(n, rnd):
    """Buat n plat unik acak, contoh 'BE 1234 AB'."""
    hasil = set()
    while len(hasil) < n:
        huruf = "".join(rnd.choices(string.ascii_uppercase, k=2))
        hasil.add(f"BE {rnd.randint(1, 9999)} {huruf}")
    return list(hasil)


def waktu_terbaik(fungsi, ulang=ULANG):
    """Waktu tercepat (detik) dari beberapa kali menjalankan fungsi."""
    terbaik = float("inf")
    for _ in range(ulang):
        t0 = time.perf_counter()
        fungsi()
        terbaik = min(terbaik, time.perf_counter() - t0)
    return terbaik


def uji_urut(rnd):
    print("1. Pengurutan: bubble sort vs merge_sort")
    for n in (500, 1000, 2000, 4000):
        data = [rnd.randint(0, 10**6) for _ in range(n)]
        assert bubble_sort(data) == merge_sort(data) == sorted(data)
        tb = waktu_terbaik(lambda: bubble_sort(data)) * 1000
        tm = waktu_terbaik(lambda: merge_sort(data)) * 1000
        print(f"  n={n:>6} bubble={tb:9.1f} ms merge={tm:7.1f} ms x{tb / tm:6.1f} "
              f"teori n^2={n * (n - 1) // 2} nlogn={round(n * math.log2(n))}")


def uji_cari(rnd):
    print("2. Pencarian plat: linear vs binary_search")
    for n in (1000, 10000, 100000):
        plat = plat_acak(n, rnd)
        target = rnd.sample(plat, 50)
        t0 = time.perf_counter()
        indeks = merge_sort(plat)
        bangun = (time.perf_counter() - t0) * 1000
        for t in target:
            assert plat[cari_linear_plat(plat, t)] == indeks[binary_search(indeks, t)] == t
        tl = waktu_terbaik(lambda: [cari_linear_plat(plat, t) for t in target]) / len(target) * 1e6
        tb = waktu_terbaik(lambda: [binary_search(indeks, t) for t in target]) / len(target) * 1e6
        impas = math.ceil(bangun * 1000 / (tl - tb))
        print(f"  n={n:>7} linear={tl:9.1f} us binary={tb:6.1f} us x{tl / tb:7.1f} "
              f"indeks={bangun:7.1f} ms impas={impas}")


def uji_cache(rnd):
    print("3. Efek cache indeks plat (5000 mobil, 20 pencarian berturut-turut)")
    plat = plat_acak(5000, rnd)
    target = rnd.sample(plat, 20)

    def tanpa_cache():
        for t in target:
            binary_search(merge_sort(plat), t)

    def dengan_cache():
        indeks = merge_sort(plat)
        for t in target:
            binary_search(indeks, t)

    a = waktu_terbaik(tanpa_cache) * 1000
    b = waktu_terbaik(dengan_cache) * 1000
    print(f"  tanpa cache={a:.1f} ms ({a / 20:.2f}/cari) cache={b:.1f} ms ({b / 20:.2f}/cari) x{a / b:.1f}")


if __name__ == "__main__":
    print(f"Python {platform.python_version()} | seed {SEED} | tercepat dari {ULANG} ulang")
    rnd = random.Random(SEED)
    uji_urut(rnd)
    uji_cari(rnd)
    uji_cache(rnd)
