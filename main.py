"""main.py - titik masuk aplikasi UniRental Mobil.

Jalankan:  python main.py   (browser terbuka otomatis)
"""
import os

from rental.services import RentalService
from rental.storage import Storage
from rental.web import AplikasiWeb


def main():
    """Siapkan penyimpanan & service, lalu jalankan server web lokal."""
    folder_data = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
    service = RentalService(Storage(folder_data))
    AplikasiWeb(service).jalankan()


if __name__ == "__main__":
    main()
