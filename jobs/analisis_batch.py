import os
from pyspark.sql import SparkSession, functions as F
from pyspark.ml import Pipeline
from pyspark.ml.feature import VectorAssembler, StandardScaler
from pyspark.ml.clustering import KMeans

BASE = os.getenv("DATA_BASE", "hdfs://namenode:8020/user/hadoop")
spark = (SparkSession.builder.appName("UAS-Analisis-Batch")
         .config("spark.sql.session.timeZone", "UTC")
         .config("spark.sql.shuffle.partitions", "16").getOrCreate())
spark.sparkContext.setLogLevel("WARN")

def simpan(df, nama):
    df.write.mode("overwrite").parquet(f"{BASE}/output/{nama}")
    (spark.read.parquet(f"{BASE}/output/{nama}").coalesce(1).write.mode("overwrite")
     .option("header", True).csv(f"{BASE}/output/csv/{nama}"))

# 1. Semua kolom dibaca sebagai string (ID 19 digit aman, tanpa inferSchema)
raw = spark.read.option("header", True).csv(f"{BASE}/raw/kz.csv")
n_raw = raw.count()

# 2. Perbaiki baris 6 kolom: harga terbaca di category_code, user_id di brand
geser = F.coalesce(F.col("category_id").isNull() & F.col("price").isNull()
                   & F.col("category_code").rlike(r"^\d+(\.\d+)?$"), F.lit(False))
n_geser = raw.filter(geser).count()
fix = raw.select(
    "event_time", "order_id", "product_id", "category_id",
    F.when(~geser, F.col("category_code")).alias("category_code"),
    F.when(~geser, F.col("brand")).alias("brand"),
    F.when(geser, F.col("category_code")).otherwise(F.col("price")).cast("double").alias("price"),
    F.when(geser, F.col("brand")).otherwise(F.col("user_id")).alias("user_id"))

# 3. Duplikat, tipe data, nilai kosong, nilai tidak wajar
unik = fix.dropDuplicates()
n_unik = unik.count()
typed = unik.withColumn("waktu", F.to_timestamp(
    F.regexp_replace("event_time", " UTC$", ""), "yyyy-MM-dd HH:mm:ss"))
ok_waktu = F.coalesce(F.year("waktu") >= 2020, F.lit(False))
n_waktu = typed.filter(~ok_waktu).count()
t = typed.filter(ok_waktu)
n_harga = t.filter(F.col("price").isNull() | (F.col("price") <= 0)).count()
(t.filter(F.col("price") > 0)
 .fillna({"category_code": "tidak_diketahui", "brand": "tidak_diketahui"})
 .withColumn("kategori_utama", F.split("category_code", r"\.")[0])
 .withColumn("tanggal", F.to_date("waktu"))
 .withColumn("bulan", F.date_format("waktu", "yyyy-MM"))
 .drop("event_time")
 .write.mode("overwrite").parquet(f"{BASE}/clean/penjualan"))
bersih = spark.read.parquet(f"{BASE}/clean/penjualan")
bersih.createOrReplaceTempView("penjualan")

simpan(spark.createDataFrame(
    [("baris_mentah", n_raw), ("baris_6_kolom_diperbaiki", n_geser),
     ("duplikat_dibuang", n_raw - n_unik), ("waktu_tidak_valid_dibuang", n_waktu),
     ("harga_kosong_atau_nol_dibuang", n_harga), ("baris_bersih", bersih.count()),
     ("baris_dengan_user_id", bersih.filter("user_id IS NOT NULL").count()),
     ("jumlah_pesanan", bersih.select("order_id").distinct().count()),
     ("jumlah_pelanggan", bersih.select("user_id").dropna().distinct().count())],
    ["metrik", "nilai"]), "kualitas_data")

# P1 (DataFrame API): tren bulanan
simpan(bersih.groupBy("bulan").agg(
    F.countDistinct("tanggal").alias("hari_aktif"),
    F.countDistinct("order_id").alias("pesanan"),
    F.count("*").alias("item"),
    F.round(F.sum("price"), 2).alias("pendapatan"),
    F.round(100 * F.avg(F.col("user_id").isNotNull().cast("int")), 1).alias("persen_ada_user"))
    .withColumn("rata_per_pesanan", F.round(F.col("pendapatan") / F.col("pesanan"), 2))
    .withColumn("pendapatan_per_hari", F.round(F.col("pendapatan") / F.col("hari_aktif"), 2))
    .orderBy("bulan"), "tren_bulanan")

# P2 (Spark SQL): kategori, subkategori, brand
for kolom, nama in [("kategori_utama", "kategori"), ("category_code", "subkategori"), ("brand", "brand")]:
    simpan(spark.sql(f"""
        SELECT {kolom}, COUNT(*) AS item, ROUND(SUM(price), 2) AS pendapatan,
               ROUND(100 * SUM(price) / SUM(SUM(price)) OVER (), 2) AS persen
        FROM penjualan GROUP BY {kolom} ORDER BY pendapatan DESC LIMIT 15"""), f"top_{nama}")

# P3 (Spark SQL): waktu belanja (UTC)
simpan(spark.sql("""SELECT HOUR(waktu) AS jam, COUNT(DISTINCT order_id) AS pesanan,
    ROUND(SUM(price), 2) AS pendapatan FROM penjualan GROUP BY HOUR(waktu) ORDER BY jam"""), "per_jam")
simpan(spark.sql("""SELECT WEEKDAY(tanggal) AS no_hari, COUNT(DISTINCT order_id) AS pesanan,
    ROUND(SUM(price), 2) AS pendapatan FROM penjualan GROUP BY 1 ORDER BY 1"""), "per_hari")

# P4 (MLlib): segmentasi pelanggan RFM + KMeans
akhir = bersih.agg(F.max("tanggal")).first()[0]
rfm = (bersih.filter("user_id IS NOT NULL").groupBy("user_id").agg(
    F.datediff(F.lit(akhir), F.max("tanggal")).alias("recency"),
    F.countDistinct("order_id").alias("frequency"),
    F.sum("price").alias("monetary")))
x = (rfm.withColumn("r", F.log1p("recency")).withColumn("f", F.log1p("frequency"))
     .withColumn("m", F.log1p("monetary"))).cache()
model = Pipeline(stages=[VectorAssembler(inputCols=["r", "f", "m"], outputCol="v"),
                         StandardScaler(inputCol="v", outputCol="features", withMean=True),
                         KMeans(k=4, seed=42)]).fit(x)
seg = model.transform(x)
total = seg.agg(F.sum("monetary")).first()[0]
simpan(seg.groupBy(F.col("prediction").alias("klaster")).agg(
    F.count("*").alias("pelanggan"),
    F.round(F.avg("recency"), 1).alias("recency_rata"),
    F.round(F.avg("frequency"), 2).alias("frequency_rata"),
    F.round(F.avg("monetary"), 2).alias("monetary_rata"),
    F.round(100 * F.sum("monetary") / F.lit(total), 2).alias("persen_pendapatan"))
    .orderBy(F.desc("monetary_rata")), "segmen_pelanggan")
spark.stop()
