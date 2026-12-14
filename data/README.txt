METADATA DATASET

Nama dataset: eCommerce purchase history from electronics store
Nama berkas: kz.csv
Sumber/URL unduhan:
https://www.kaggle.com/datasets/mkechinov/ecommerce-purchase-history-from-electronics-store

Pengunggah dataset di Kaggle: Michael Kechinov (@mkechinov)
Sumber/pengumpul yang disebut pada halaman dataset: Open CDP (REES46)
Periode menurut deskripsi sumber: April 2020-November 2020
Rentang timestamp pada berkas lokal: Januari 2020-November 2020
Catatan validasi: 19.631 baris memiliki timestamp tahun 1970 dan dikeluarkan
oleh analisis. Keluaran Januari-Maret berasal dari timestamp yang benar-benar
ada pada berkas lokal, meskipun berbeda dari periode pada deskripsi sumber;
konfirmasi versi dataset sebelum menyimpulkan tren periode tersebut.

Lisensi/ketentuan penggunaan:
Kaggle menampilkan label "Data files © Original Authors" dan tidak mencantumkan
URL lisensi terpisah pada halaman dataset. Deskripsi dataset menyatakan bahwa
data boleh digunakan gratis dengan mencantumkan sumber dataset dan REES46.
Cantumkan kedua atribusi tersebut pada laporan; jangan menyebutnya berlisensi
Creative Commons atau lisensi lain yang tidak dinyatakan di halaman sumber.
Halaman sumber/atribusi REES46: https://rees46.com/en/open-cdp

Tanggal unduh berkas lokal (YYYY-MM-DD): 2026-11-30

Ukuran berkas: 298.649.047 byte (sekitar 298,65 MB)
Jumlah baris data (tanpa header): 2.633.521
Jumlah kolom: 8
Format: CSV

KAMUS DATA

event_time    Waktu kejadian/transaksi
order_id      Identitas pesanan
product_id    Identitas produk
category_id   Identitas kategori
category_code Kode kategori/subkategori produk
brand         Merek produk
price         Harga produk pada kejadian
user_id       Identitas pengguna

Deskripsi pada halaman sumber menyatakan setiap baris mewakili suatu kejadian
yang terkait dengan produk dan pengguna. Pemeriksaan berkas lokal menemukan
timestamp dari Januari sampai November 2020, serta 19.631 timestamp tahun
1970. Job Spark mempertahankan timestamp mulai tahun 2020, sehingga hasil
bulanan mencakup Januari-November. Perbedaan dengan periode yang dinyatakan di
halaman sumber perlu dikonfirmasi; tanggal dan rentang pada laporan harus
membedakan metadata sumber dari isi berkas yang dianalisis.
