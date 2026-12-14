# Jalur lanjutan: Kafka + Spark Structured Streaming + Cassandra

Pembagian berkas mengikuti peran pada pipeline dan panduan:

- `buat_event.py` menyiapkan sampai 120.000 event historis sebagai JSON Lines; file ini bukan producer Kafka.
- `docker-compose.yml` menjalankan service broker Kafka dan Cassandra.
- `jobs/streaming.py` adalah satu job Spark Structured Streaming yang membaca topic Kafka, mengagregasi event per menit, lalu menulis ringkasan melalui connector Cassandra.
- `skema.cql` membuat keyspace dan tabel untuk pola kueri Cassandra.

Kafka dan Cassandra tidak memerlukan skrip Python tersendiri pada alur ini: keduanya adalah service, sedangkan Spark menjadi penghubung pemrosesan. Pengiriman event dilakukan dengan Kafka console producer seperti contoh pada panduan.

Jalankan dari folder utama setelah jalur batch berhasil. Kafka dan Cassandra dijalankan sebagai container Docker; tidak perlu menginstal aplikasi terpisah. Jalur ini membutuhkan resource lebih besar (panduan menyarankan RAM 16 GB). Untuk menghemat RAM, hentikan sementara ResourceManager dan NodeManager; HDFS dan Spark tetap diperlukan.

```powershell
python .\streaming\buat_event.py
docker compose stop resourcemanager nodemanager
docker compose --profile streaming up -d kafka cassandra
docker compose --profile streaming exec -T kafka /opt/kafka/bin/kafka-topics.sh --create --if-not-exists --topic transaksi --bootstrap-server kafka:9092 --partitions 3 --replication-factor 1
docker compose --profile streaming exec -T cassandra nodetool status
```

Tunggu sampai status Cassandra `UN`, lalu terapkan skema:

```powershell
docker compose --profile streaming cp .\streaming\skema.cql cassandra:/tmp/skema.cql
docker compose --profile streaming exec -T cassandra cqlsh -f /tmp/skema.cql
```

Terminal PowerShell pertama (job streaming):

```powershell
docker compose --profile streaming exec -T spark-master /opt/spark/bin/spark-submit --master spark://spark-master:7077 --total-executor-cores 1 --conf spark.jars.ivy=/tmp/.ivy2 --packages org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.9,com.datastax.spark:spark-cassandra-connector_2.12:3.5.1 /opt/jobs/streaming.py
```

Terminal PowerShell kedua (kirim event; redirection dijalankan di dalam container):

```powershell
docker compose --profile streaming cp .\data\events.jsonl kafka:/tmp/events.jsonl
docker compose --profile streaming exec -T kafka /bin/sh -c "/opt/kafka/bin/kafka-console-producer.sh --bootstrap-server kafka:9092 --topic transaksi < /tmp/events.jsonl"
```

Periksa hasil:

```powershell
docker compose --profile streaming exec -T cassandra cqlsh -e "SELECT * FROM uas.ringkasan_per_menit WHERE kategori='electronics' LIMIT 20;"
```

Hentikan job Spark dengan `Ctrl+C` pada terminal pertama. Setelah verifikasi, hentikan service bonus dan pulihkan YARN:

```powershell
docker compose --profile streaming stop kafka cassandra
docker compose start resourcemanager nodemanager
```
