#!/bin/bash
# Menjalankan seluruh jalur batch (Linux/macOS/Git Bash)
set -e
export MSYS_NO_PATHCONV=1
test -f data/kz.csv || { echo "data/kz.csv belum ada"; exit 1; }
docker compose up -d --build
sleep 30
docker compose cp data/kz.csv namenode:/tmp/kz.csv
docker compose cp mapreduce/mapper.sh namenode:/tmp/mapper.sh
docker compose cp mapreduce/reducer.sh namenode:/tmp/reducer.sh
nn() { docker compose exec -T namenode "$@"; }
nn hdfs dfsadmin -safemode wait
nn hdfs dfs -mkdir -p /user/hadoop/raw
nn hdfs dfs -put -f /tmp/kz.csv /user/hadoop/raw/
nn hdfs dfs -ls -h /user/hadoop/raw
echo "== MapReduce (Hadoop Streaming)"
nn hdfs dfs -rm -r -f /user/hadoop/output/mapreduce_kategori
nn yarn jar /opt/hadoop/share/hadoop/tools/lib/hadoop-streaming-3.4.2.jar \
  -files /tmp/mapper.sh,/tmp/reducer.sh \
  -mapper "bash mapper.sh" -reducer "bash reducer.sh" \
  -input /user/hadoop/raw/kz.csv -output /user/hadoop/output/mapreduce_kategori
nn hdfs dfs -cat /user/hadoop/output/mapreduce_kategori/part-*
nn rm -f /tmp/mapreduce_kategori.tsv
nn hdfs dfs -getmerge /user/hadoop/output/mapreduce_kategori /tmp/mapreduce_kategori.tsv
docker compose cp namenode:/tmp/mapreduce_kategori.tsv hasil/mapreduce_kategori.tsv
hdfs_acl() { nn hdfs dfs -setfacl -m user:spark:rwx "$1"; }
hdfs_acl /user/hadoop
hdfs_acl /user/hadoop/output
echo "== Spark batch"
docker compose exec -T spark-master /opt/spark/bin/spark-submit \
  --master spark://spark-master:7077 --driver-memory 1g --executor-memory 1g \
  --conf spark.driver.host=spark-master --conf spark.executor.cores=2 \
  --conf spark.hadoop.fs.defaultFS=hdfs://namenode:8020 \
  --conf spark.hadoop.dfs.replication=1 /opt/jobs/analisis_batch.py
echo "== Ambil CSV hasil"
nn rm -rf /tmp/csv
nn hdfs dfs -get /user/hadoop/output/csv /tmp/csv
rm -rf hasil/csv
docker compose cp namenode:/tmp/csv hasil/csv
echo "== Buat grafik dan workbook Excel"
python3 visualisasi/visualisasi.py
echo "Selesai. Excel, CSV, dan grafik tersedia di folder hasil."
