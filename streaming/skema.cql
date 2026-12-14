CREATE KEYSPACE IF NOT EXISTS uas WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1};
CREATE TABLE IF NOT EXISTS uas.ringkasan_per_menit (
  kategori text, waktu_mulai timestamp, jumlah bigint, total double,
  PRIMARY KEY ((kategori), waktu_mulai)
) WITH CLUSTERING ORDER BY (waktu_mulai DESC);
