$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

function Invoke-Docker {
    param([string[]]$DockerArgs)

    & docker @DockerArgs
    if ($LASTEXITCODE -ne 0) {
        throw "Perintah 'docker $($DockerArgs -join ' ')' gagal dengan exit code $LASTEXITCODE."
    }
}

function Invoke-Namenode {
    param([string[]]$ContainerCommand)

    Invoke-Docker -DockerArgs (@("compose", "exec", "-T", "namenode") + $ContainerCommand)
}

if (-not (Test-Path -LiteralPath "data\kz.csv" -PathType Leaf)) {
    throw "data\kz.csv belum ada. Letakkan dataset kz.csv di folder data."
}

Invoke-Docker -DockerArgs @("compose", "up", "-d", "--build")
Start-Sleep -Seconds 30

Invoke-Docker -DockerArgs @("compose", "cp", "data\kz.csv", "namenode:/tmp/kz.csv")
Invoke-Docker -DockerArgs @("compose", "cp", "mapreduce\mapper.sh", "namenode:/tmp/mapper.sh")
Invoke-Docker -DockerArgs @("compose", "cp", "mapreduce\reducer.sh", "namenode:/tmp/reducer.sh")

Invoke-Namenode -ContainerCommand @("hdfs", "dfsadmin", "-safemode", "wait")
Invoke-Namenode -ContainerCommand @("hdfs", "dfs", "-mkdir", "-p", "/user/hadoop/raw")
Invoke-Namenode -ContainerCommand @("hdfs", "dfs", "-put", "-f", "/tmp/kz.csv", "/user/hadoop/raw/")
Invoke-Namenode -ContainerCommand @("hdfs", "dfs", "-ls", "-h", "/user/hadoop/raw")

Write-Output "== MapReduce (Hadoop Streaming)"
Invoke-Namenode -ContainerCommand @("hdfs", "dfs", "-rm", "-r", "-f", "/user/hadoop/output/mapreduce_kategori")
Invoke-Namenode -ContainerCommand @(
    "yarn", "jar", "/opt/hadoop/share/hadoop/tools/lib/hadoop-streaming-3.4.2.jar",
    "-files", "/tmp/mapper.sh,/tmp/reducer.sh",
    "-mapper", "bash mapper.sh", "-reducer", "bash reducer.sh",
    "-input", "/user/hadoop/raw/kz.csv", "-output", "/user/hadoop/output/mapreduce_kategori"
)
Invoke-Namenode -ContainerCommand @("hdfs", "dfs", "-cat", "/user/hadoop/output/mapreduce_kategori/part-*")
Invoke-Namenode -ContainerCommand @("rm", "-f", "/tmp/mapreduce_kategori.tsv")
Invoke-Namenode -ContainerCommand @(
    "hdfs", "dfs", "-getmerge", "/user/hadoop/output/mapreduce_kategori",
    "/tmp/mapreduce_kategori.tsv"
)
Invoke-Docker -DockerArgs @(
    "compose", "cp", "namenode:/tmp/mapreduce_kategori.tsv",
    "hasil/mapreduce_kategori.tsv"
)

Invoke-Namenode -ContainerCommand @("hdfs", "dfs", "-setfacl", "-m", "user:spark:rwx", "/user/hadoop")
Invoke-Namenode -ContainerCommand @("hdfs", "dfs", "-setfacl", "-m", "user:spark:rwx", "/user/hadoop/output")

Write-Output "== Spark batch"
Invoke-Docker -DockerArgs @(
    "compose", "exec", "-T", "spark-master", "/opt/spark/bin/spark-submit",
    "--master", "spark://spark-master:7077", "--driver-memory", "1g", "--executor-memory", "1g",
    "--conf", "spark.driver.host=spark-master", "--conf", "spark.executor.cores=2",
    "--conf", "spark.hadoop.fs.defaultFS=hdfs://namenode:8020",
    "--conf", "spark.hadoop.dfs.replication=1", "/opt/jobs/analisis_batch.py"
)

Write-Output "== Ambil CSV hasil"
Invoke-Namenode -ContainerCommand @("rm", "-rf", "/tmp/csv")
Invoke-Namenode -ContainerCommand @("hdfs", "dfs", "-get", "/user/hadoop/output/csv", "/tmp/csv")
if (Test-Path -LiteralPath "hasil\csv") {
    Remove-Item -LiteralPath "hasil\csv" -Recurse -Force
}
Invoke-Docker -DockerArgs @("compose", "cp", "namenode:/tmp/csv", "hasil/csv")

Write-Output "== Buat grafik dan workbook Excel"
& python ".\visualisasi\visualisasi.py"
if ($LASTEXITCODE -ne 0) {
    throw "Pembuatan CSV perbandingan, Excel, atau grafik gagal dengan exit code $LASTEXITCODE."
}

Write-Output "Selesai. Excel, CSV, dan grafik tersedia di folder hasil."
