"""Kafka -> Spark Structured Streaming -> Cassandra"""
from pyspark.sql import SparkSession, functions as F
from pyspark.sql.types import StructType, StringType, DoubleType, TimestampType

skema = (StructType().add("id_transaksi", StringType()).add("waktu", TimestampType())
         .add("kategori", StringType()).add("nilai", DoubleType()))
spark = (SparkSession.builder.appName("UAS-Streaming")
         .config("spark.sql.session.timeZone", "UTC")
         .config("spark.sql.shuffle.partitions", "4")
         .config("spark.cassandra.connection.host", "cassandra").getOrCreate())
mentah = (spark.readStream.format("kafka").option("kafka.bootstrap.servers", "kafka:9092")
          .option("subscribe", "transaksi").option("startingOffsets", "earliest").load())
event = mentah.select(F.from_json(F.col("value").cast("string"), skema).alias("e")).select("e.*")
per_menit = (event.withWatermark("waktu", "2 minutes")
             .groupBy(F.window("waktu", "1 minute"), "kategori")
             .agg(F.count("*").alias("jumlah"), F.sum("nilai").alias("total"))
             .select(F.col("window.start").alias("waktu_mulai"), "kategori", "jumlah", "total"))

def simpan(df, batch_id):
    (df.write.format("org.apache.spark.sql.cassandra").mode("append")
     .options(keyspace="uas", table="ringkasan_per_menit").save())

(per_menit.writeStream.outputMode("update").foreachBatch(simpan)
 .option("checkpointLocation", "hdfs://namenode:8020/user/hadoop/checkpoint/streaming")
 .start().awaitTermination())
