# UAS Analisis Big Data: Analisis Penjualan Toko Elektronik (Docker, Hadoop, Spark)

Pipeline: `kz.csv -> HDFS -> MapReduce (YARN) + Spark batch -> Parquet di HDFS -> CSV -> Excel dan grafik`

## Prasyarat
- Docker Desktop dengan Docker Compose, sedang berjalan.
- Alokasikan minimal 6 GB RAM ke Docker Desktop; sediakan sekitar 20 GB ruang disk kosong dan koneksi internet untuk mengunduh image.
- Dataset `kz.csv` tersedia secara lokal di `data/` (dataset tidak disimpan di GitHub).
- Python 3 dengan paket `pandas`, `matplotlib`, dan `openpyxl` untuk membuat grafik dan workbook Excel.
- Jalur streaming Kafka + Cassandra bersifat opsional dan lebih berat; panduan menyarankan RAM 16 GB untuk jalur ini.

## 1. Unggah kode ke GitHub
Buat repository kosong di GitHub. Dari PowerShell, pindah ke folder proyek:

```powershell
cd "D:\baru 1\UAS ABD\proyek-uas"
```

Inisialisasi dan unggah kode (ganti `USERNAME` dan `NAMA-REPO` dengan milikmu):

```powershell
git init -b main
git add .
git status
git check-ignore data\kz.csv
git commit -m "Tambahkan proyek analisis big data"
git remote add origin https://github.com/USERNAME/NAMA-REPO.git
git push -u origin main
```

`git check-ignore` seharusnya menampilkan `data\kz.csv`: dataset berukuran besar sengaja tidak diunggah. Unduh dataset dari [Kaggle](https://www.kaggle.com/datasets/mkechinov/ecommerce-purchase-history-from-electronics-store), lalu letakkan sebagai `data\kz.csv`. Jika proyek sudah di-clone dari GitHub, lewati `git init` dan langkah unggah; cukup pastikan dataset ada.

Untuk mengambil kode di komputer lain:

```powershell
git clone https://github.com/USERNAME/NAMA-REPO.git
cd NAMA-REPO
```

Setelah itu, unduh dan letakkan dataset di `data\kz.csv` pada komputer tersebut juga.

> `git push` hanya mengunggah kode ke GitHub. Pipeline dijalankan secara lokal oleh Docker Desktop; image tidak diunggah ke Docker Hub.

## 2. Jalankan pipeline di Windows
Dari folder proyek, pastikan dataset ada dan konfigurasi Compose valid:

```powershell
Test-Path .\data\kz.csv
docker compose config --quiet
```

Perintah pertama harus menghasilkan `True`. Jalankan seluruh pipeline:

```powershell
python -m pip install pandas matplotlib openpyxl
.\run_all.ps1
```

Skrip tersebut membangun image Spark lokal dan menyalakan Hadoop, YARN, serta Spark; mengirim dataset dan skrip MapReduce ke container; mengunggah data ke HDFS; menjalankan Hadoop Streaming di YARN dan analisis batch Spark; menyalin hasil MapReduce dan CSV ke komputer; lalu membuat workbook Excel dan grafik. Tunggu sampai muncul pesan `Selesai`.

Jalankan ulang visualisasi/ekspor kapan saja dari folder proyek:

```powershell
python .\visualisasi\visualisasi.py
```

Paket Python cukup dipasang sekali. Untuk Linux/macOS/Git Bash, gunakan `bash run_all.sh` dari folder proyek. Jangan menjalankan skrip Bash langsung dari PowerShell Windows.

Pada build pertama, Docker perlu mengunduh image sehingga proses dapat memerlukan waktu. Nama proyek/container di Docker menggunakan awalan `project-uas-analisis-big-data` (slug tanpa spasi, sesuai batasan Docker). Tidak perlu menjalankan `docker push`.

Jika Docker Desktop masih menampilkan stack lama bernama `proyek-uas`, hentikan stack lama sebelum menjalankan skrip:

```powershell
docker compose -p proyek-uas down
```

Perintah tersebut tidak menghapus volume HDFS.

## 3. Buka dashboard
Setelah `run_all.ps1` menyalakan klaster, buka:

- **HDFS NameNode:** [http://localhost:9870](http://localhost:9870). `Live Nodes = 1` berarti satu DataNode terdaftar dan aktif.
- **YARN ResourceManager:** [http://localhost:8088](http://localhost:8088). Periksa aplikasi Hadoop Streaming dan status akhirnya.
- **Spark Master:** [http://localhost:8080](http://localhost:8080). Periksa worker Spark dan aplikasi batch.

YARN digunakan oleh job MapReduce; job Spark berjalan pada klaster Spark standalone. Dashboard tetap tersedia selama container berjalan.

## 4. Periksa status dan hasil
Periksa container:

```powershell
docker compose ps
```

Periksa DataNode dan status aplikasi YARN:

```powershell
docker compose exec -T namenode hdfs dfsadmin -report
docker compose exec -T resourcemanager yarn application -list -appStates ALL
```

Lokasi keluaran:

| Keluaran | Lokasi |
|---|---|
| Data mentah di HDFS | `/user/hadoop/raw/kz.csv` |
| Data bersih Parquet di HDFS | `/user/hadoop/clean/penjualan` |
| Hasil analisis CSV di HDFS | `/user/hadoop/output/csv` |
| Hasil Hadoop Streaming yang disalin ke komputer | `hasil/mapreduce_kategori.tsv` |
| CSV hasil yang disalin ke komputer | `hasil/csv/` |
| Perbandingan MapReduce dan Spark (CSV) | `hasil/perbandingan_mapreduce_spark.csv` |
| Workbook Excel berisi tabel dan grafik | `hasil/laporan_analisis.xlsx` |
| Enam grafik PNG | `hasil/grafik/` |

Verifikasi CSV dan grafik lokal:

```powershell
Get-ChildItem .\hasil\csv -Recurse -Filter *.csv
Get-ChildItem .\hasil\grafik -Filter *.png
```

Untuk bukti laporan, ambil tangkapan layar dashboard HDFS (termasuk `Live Nodes = 1`), status aplikasi di YARN, worker di Spark, serta folder CSV dan grafik. Dataset berisi 2.633.521 baris data; cantumkan atribusi dan keterangan dataset dari [data/README.txt](data/README.txt).

## Uji YARN
    docker compose exec resourcemanager yarn jar /opt/hadoop/share/hadoop/mapreduce/hadoop-mapreduce-examples-3.4.2.jar pi 10 15

## Struktur
| Path | Isi |
|---|---|
| docker-compose.yml, config, spark/ | klaster Hadoop, Spark, serta service Kafka/Cassandra opsional |
| jobs/analisis_batch.py | pembersihan dan analisis batch dengan Spark |
| jobs/streaming.py | Spark Structured Streaming: membaca Kafka dan menulis ringkasan ke Cassandra |
| mapreduce/ | mapper dan reducer Hadoop Streaming (bash + awk) |
| visualisasi/ | pembuat grafik |
| hasil/csv_referensi/ | hasil uji lokal (Spark local mode, bukan klaster) |
| streaming/buat_event.py | membentuk replay event JSON Lines dari dataset |
| streaming/skema.cql | skema keyspace dan tabel Cassandra |

## Data
`kz.csv`: 2.633.521 baris data, 8 kolom, 298.649.047 byte (sekitar 298,65 MB); jumlah baris memenuhi syarat minimal 1 juta. Dataset tidak disertakan di repositori. Sumber yang digunakan adalah [eCommerce purchase history from electronics store di Kaggle](https://www.kaggle.com/datasets/mkechinov/ecommerce-purchase-history-from-electronics-store). Deskripsi sumber menyebut April–November 2020, sedangkan timestamp pada berkas lokal yang dianalisis mencakup Januari–November 2020; 19.631 timestamp tahun 1970 dibuang oleh proses pembersihan. Karena itu, hasil Januari–Maret mengikuti isi berkas lokal dan perbedaan metadata ini perlu dikonfirmasi sebelum interpretasi tren. Detail sumber, atribusi, lisensi, dan kamus data ada di [data/README.txt](data/README.txt).

## Kesesuaian UAS dan keluaran
- Data mentah dimuat ke HDFS; Hadoop Streaming menjalankan agregasi kategori di YARN.
- Job Spark membersihkan data (duplikat, waktu, harga, nilai kosong), menyimpan data bersih dan hasil analisis dalam Parquet di HDFS, lalu mengekspor CSV.
- Analisis mencakup tren bulanan, kategori/brand, waktu transaksi, dan segmentasi pelanggan (Spark MLlib); beberapa agregasi dijalankan dengan Spark SQL.
- Kafka + Spark Structured Streaming + Cassandra adalah jalur bonus yang dijalankan terpisah dengan profile `streaming`; jalur batch tidak menyalakan layanan tambahan tersebut.
- Laporan maksimal 15 halaman, video demo maksimal 10 menit, dan presentasi adalah berkas penyerahan terpisah yang perlu disiapkan tim.

## Jalur bonus: Kafka + Spark Structured Streaming + Cassandra

Komponen dipisahkan berdasarkan peran, bukan dibuat menjadi satu program Python untuk setiap teknologi: `docker-compose.yml` menjalankan broker Kafka dan database Cassandra, `streaming/buat_event.py` menyiapkan file event, `jobs/streaming.py` adalah aplikasi Spark yang membaca Kafka sekaligus menulis hasil ke Cassandra, dan `streaming/skema.cql` mendefinisikan tabel Cassandra. Pola ini mengikuti panduan yang menempatkan Spark Structured Streaming sebagai penghubung Kafka dan Cassandra.

Jalankan setelah pipeline batch berhasil. Kafka dan Cassandra berjalan sebagai container Docker dan tidak memerlukan instalasi aplikasi terpisah. Untuk mengurangi penggunaan RAM, hentikan ResourceManager dan NodeManager selama streaming; HDFS dan Spark tetap aktif:

```powershell
python .\streaming\buat_event.py
docker compose stop resourcemanager nodemanager
docker compose --profile streaming up -d kafka cassandra
docker compose --profile streaming exec -T kafka /opt/kafka/bin/kafka-topics.sh --create --if-not-exists --topic transaksi --bootstrap-server kafka:9092 --partitions 3 --replication-factor 1
docker compose --profile streaming exec -T cassandra nodetool status
```

Tunggu sampai Cassandra menampilkan status `UN`, lalu siapkan skema:

```powershell
docker compose --profile streaming cp .\streaming\skema.cql cassandra:/tmp/skema.cql
docker compose --profile streaming exec -T cassandra cqlsh -f /tmp/skema.cql
```

Di terminal PowerShell pertama, jalankan Spark Structured Streaming:

```powershell
docker compose --profile streaming exec -T spark-master /opt/spark/bin/spark-submit --master spark://spark-master:7077 --total-executor-cores 1 --conf spark.jars.ivy=/tmp/.ivy2 --packages org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.9,com.datastax.spark:spark-cassandra-connector_2.12:3.5.1 /opt/jobs/streaming.py
```

Di terminal PowerShell kedua, kirim event. Penyalinan berkas dan redirection dilakukan di dalam container agar kompatibel dengan PowerShell:

```powershell
docker compose --profile streaming cp .\data\events.jsonl kafka:/tmp/events.jsonl
docker compose --profile streaming exec -T kafka /bin/sh -c "/opt/kafka/bin/kafka-console-producer.sh --bootstrap-server kafka:9092 --topic transaksi < /tmp/events.jsonl"
```

Periksa hasil agregasi per menit di Cassandra:

```powershell
docker compose --profile streaming exec -T cassandra cqlsh -e "SELECT * FROM uas.ringkasan_per_menit WHERE kategori='electronics' LIMIT 20;"
```

Hentikan proses Spark dengan `Ctrl+C` pada terminal pertama. Setelah verifikasi, service YARN dapat dinyalakan kembali:

```powershell
docker compose --profile streaming stop kafka cassandra
docker compose start resourcemanager nodemanager
```

Kafka menggunakan KRaft (tanpa ZooKeeper), topic `transaksi` memiliki tiga partisi, dan tabel Cassandra memakai partition key `kategori` serta clustering key `waktu_mulai`. Untuk detail implementasi, lihat [streaming/README.md](streaming/README.md).

## Berhenti
Hentikan container tanpa menghapus data HDFS:

```powershell
docker compose down
```

Data HDFS disimpan pada named volume Docker dan tetap ada setelah container dihentikan. Jika ingin menghapus volume dan seluruh data HDFS secara permanen, gunakan `docker compose down -v`.

## Referensi
Konfigurasi dan contoh skrip diadaptasi dari Panduan UAS Analisis Big Data, Prodi S1 Sains Data Unesa.

Perubahan dari panduan: `$HADOOP_HOME` di `config` ditulis `/opt/hadoop`; image Spark ditambah numpy; versi Kafka dipatok 3.9.1.
