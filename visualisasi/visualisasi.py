"""Membuat grafik, CSV perbandingan, dan workbook Excel dari keluaran analisis."""
import glob
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from openpyxl import load_workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "hasil"))
OUT = os.path.join(ROOT, "grafik")
ANALYSES = (
    "kualitas_data",
    "tren_bulanan",
    "top_kategori",
    "top_subkategori",
    "top_brand",
    "per_jam",
    "per_hari",
    "segmen_pelanggan",
)
HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
os.makedirs(OUT, exist_ok=True)


def _csv_parts(folder):
    return sorted(glob.glob(os.path.join(folder, "*.csv")))


def pilih_sumber():
    klaster_lengkap = all(
        _csv_parts(os.path.join(ROOT, "csv", nama)) for nama in ANALYSES
    )
    if klaster_lengkap:
        return "csv"

    referensi_lengkap = all(
        os.path.isfile(os.path.join(ROOT, "csv_referensi", nama + ".csv"))
        for nama in ANALYSES
    )
    if referensi_lengkap:
        print("CSV klaster belum lengkap; memakai keluaran referensi Spark local mode.")
        return "csv_referensi"

    kurang = [
        nama
        for nama in ANALYSES
        if not _csv_parts(os.path.join(ROOT, "csv", nama))
        and not os.path.isfile(os.path.join(ROOT, "csv_referensi", nama + ".csv"))
    ]
    raise FileNotFoundError(
        "CSV analisis belum lengkap. Keluaran yang tidak ditemukan: "
        + ", ".join(kurang)
    )


SUMBER_CSV = pilih_sumber()


def baca(nama):
    if SUMBER_CSV == "csv":
        files = _csv_parts(os.path.join(ROOT, "csv", nama))
    else:
        files = [os.path.join(ROOT, "csv_referensi", nama + ".csv")]
    if not files or any(not os.path.isfile(path) for path in files):
        raise FileNotFoundError(f"CSV untuk analisis '{nama}' tidak ditemukan.")
    return pd.concat(
        [pd.read_csv(path, encoding="utf-8-sig") for path in files],
        ignore_index=True,
    )


def grafik(nama, x, y, judul, label, horizontal=False):
    fig, ax = plt.subplots(figsize=(9, 4.2))
    if horizontal:
        ax.barh(x[::-1], y[::-1], color="#1f5f99")
        ax.set_xlabel(label)
    else:
        ax.bar(x, y, color="#1f5f99")
        ax.set_ylabel(label)
        ax.tick_params(axis="x", rotation=45)
    ax.set_title(judul)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, nama + ".png"), dpi=150)
    plt.close(fig)


def baca_mapreduce():
    hasil_yarn = os.path.join(ROOT, "mapreduce_kategori.tsv")
    referensi_lokal = os.path.join(ROOT, "mapreduce_lokal.tsv")
    if os.path.isfile(hasil_yarn):
        path, sumber = hasil_yarn, "Hadoop Streaming/YARN"
    elif os.path.isfile(referensi_lokal):
        path, sumber = referensi_lokal, "MapReduce lokal (referensi)"
    else:
        raise FileNotFoundError(
            "Hasil MapReduce tidak ditemukan. Jalankan pipeline batch terlebih "
            "dahulu agar hasil YARN tersalin ke hasil/mapreduce_kategori.tsv."
        )

    data = pd.read_csv(
        path,
        sep="\t",
        header=None,
        names=["kategori", "item_mapreduce", "pendapatan_mapreduce"],
        encoding="utf-8-sig",
    )
    if data.empty or data["kategori"].isna().any():
        raise ValueError(f"Format hasil MapReduce tidak valid: {path}")
    data["item_mapreduce"] = pd.to_numeric(data["item_mapreduce"], errors="raise")
    data["pendapatan_mapreduce"] = pd.to_numeric(
        data["pendapatan_mapreduce"], errors="raise"
    )
    return data, sumber


def buat_perbandingan():
    mapreduce, sumber = baca_mapreduce()
    spark = baca("top_kategori").rename(
        columns={
            "kategori_utama": "kategori_spark",
            "item": "item_spark",
            "pendapatan": "pendapatan_spark",
            "persen": "persen_pendapatan_spark",
        }
    )
    data = mapreduce.merge(
        spark,
        left_on="kategori",
        right_on="kategori_spark",
        how="outer",
    )
    data["kategori"] = data["kategori"].combine_first(data["kategori_spark"])
    data = data.drop(columns=["kategori_spark"])
    for column in ("item_mapreduce", "item_spark"):
        data[column] = data[column].fillna(0).astype("int64")
    for column in (
        "pendapatan_mapreduce",
        "pendapatan_spark",
        "persen_pendapatan_spark",
    ):
        data[column] = data[column].fillna(0.0)
    data["sumber_mapreduce"] = sumber
    return data.sort_values("pendapatan_spark", ascending=False)


def tulis_csv_perbandingan(data):
    path = os.path.join(ROOT, "perbandingan_mapreduce_spark.csv")
    data = data.copy()
    data["pendapatan_mapreduce_juta"] = data["pendapatan_mapreduce"] / 1e6
    data["pendapatan_spark_juta"] = data["pendapatan_spark"] / 1e6
    data.to_csv(path, index=False, encoding="utf-8-sig")
    return path


def tambah_chart(
    ws, title, category_col, value_col, value_label, horizontal=False, end_row=None
):
    last_row = end_row or ws.max_row
    if last_row < 2:
        return
    chart = BarChart()
    chart.type = "bar" if horizontal else "col"
    chart.style = 10
    chart.title = title
    if horizontal:
        chart.x_axis.title = value_label
        chart.y_axis.title = "Kategori"
    else:
        chart.y_axis.title = value_label
        chart.x_axis.title = "Kategori"
    chart.height = 8
    chart.width = 15
    chart.add_data(
        Reference(ws, min_col=value_col, max_col=value_col, min_row=1, max_row=last_row),
        titles_from_data=True,
    )
    chart.set_categories(
        Reference(ws, min_col=category_col, min_row=2, max_row=last_row)
    )
    chart.legend = None
    ws.add_chart(chart, f"{get_column_letter(ws.max_column + 2)}2")


def tulis_excel(tabel, perbandingan):
    path = os.path.join(ROOT, "laporan_analisis.xlsx")
    tabel_excel = {nama: frame.copy() for nama, frame in tabel.items()}
    for nama in (
        "Tren Bulanan",
        "Kategori",
        "Subkategori",
        "Merek",
        "Per Jam",
        "Per Hari",
    ):
        tabel_excel[nama].insert(
            tabel_excel[nama].columns.get_loc("pendapatan") + 1,
            "pendapatan_juta",
            tabel_excel[nama]["pendapatan"] / 1e6,
        )
    perbandingan_excel = perbandingan.copy()
    perbandingan_excel.insert(
        perbandingan_excel.columns.get_loc("pendapatan_mapreduce") + 1,
        "pendapatan_mapreduce_juta",
        perbandingan_excel["pendapatan_mapreduce"] / 1e6,
    )
    perbandingan_excel.insert(
        perbandingan_excel.columns.get_loc("pendapatan_spark") + 1,
        "pendapatan_spark_juta",
        perbandingan_excel["pendapatan_spark"] / 1e6,
    )
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        tabel_excel["Kualitas Data"].to_excel(
            writer, sheet_name="Kualitas Data", index=False
        )
        perbandingan_excel.to_excel(
            writer, sheet_name="MapReduce vs Spark", index=False
        )
        tabel_excel["Tren Bulanan"].to_excel(
            writer, sheet_name="Tren Bulanan", index=False
        )
        tabel_excel["Kategori"].to_excel(writer, sheet_name="Kategori", index=False)
        tabel_excel["Subkategori"].to_excel(
            writer, sheet_name="Subkategori", index=False
        )
        tabel_excel["Merek"].to_excel(writer, sheet_name="Merek", index=False)
        tabel_excel["Per Jam"].to_excel(writer, sheet_name="Per Jam", index=False)
        tabel_excel["Per Hari"].to_excel(writer, sheet_name="Per Hari", index=False)
        tabel_excel["Segmen RFM"].to_excel(
            writer, sheet_name="Segmen RFM", index=False
        )

    workbook = load_workbook(path)
    for ws in workbook.worksheets:
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="1F5F99")
            cell.alignment = Alignment(horizontal="center", vertical="center")
        for column in ws.columns:
            letter = get_column_letter(column[0].column)
            width = max(
                (len(str(cell.value)) for cell in column if cell.value is not None),
                default=10,
            )
            ws.column_dimensions[letter].width = min(max(width + 2, 12), 36)
        for row in ws.iter_rows(min_row=2):
            for cell in row:
                if isinstance(cell.value, (int, float)):
                    heading = str(ws.cell(1, cell.column).value).lower()
                    if "persen" in heading:
                        cell.number_format = '0.00"%"'
                    elif heading in {
                        "hari_aktif",
                        "pesanan",
                        "item",
                        "item_mapreduce",
                        "item_spark",
                        "pelanggan",
                        "jumlah",
                        "jam",
                        "no_hari",
                        "klaster",
                    }:
                        cell.number_format = "#,##0"
                    else:
                        cell.number_format = "#,##0.00;[Red]-#,##0.00"

    tambah_chart(
        workbook["Tren Bulanan"],
        "Akumulasi price per bulan",
        1,
        6,
        "Juta satuan harga dataset",
    )
    tambah_chart(
        workbook["Kategori"],
        "Lima kategori utama",
        1,
        4,
        "Juta satuan harga dataset",
        end_row=6,
    )
    tambah_chart(
        workbook["Subkategori"],
        "Sepuluh subkategori teratas",
        1,
        4,
        "Juta satuan harga dataset",
        horizontal=True,
        end_row=min(workbook["Subkategori"].max_row, 11),
    )
    tambah_chart(
        workbook["Merek"],
        "Sepuluh merek teratas",
        1,
        4,
        "Juta satuan harga dataset",
        horizontal=True,
        end_row=min(workbook["Merek"].max_row, 11),
    )
    tambah_chart(
        workbook["Per Jam"],
        "Jumlah pesanan per jam UTC",
        1,
        2,
        "Jumlah pesanan",
    )
    tambah_chart(
        workbook["Per Hari"],
        "Akumulasi price per hari",
        2,
        5,
        "Juta satuan harga dataset",
    )
    tambah_chart(
        workbook["Segmen RFM"],
        "Kontribusi per klaster",
        1,
        6,
        "Persen",
    )

    comparison = workbook["MapReduce vs Spark"]
    chart = BarChart()
    chart.type = "col"
    chart.style = 10
    chart.title = "Perbandingan nilai MapReduce dan Spark"
    chart.y_axis.title = "Nilai price"
    chart.x_axis.title = "Kategori"
    chart.height = 8
    chart.width = 15
    for column in (4, 7):
        chart.add_data(
            Reference(
                comparison,
                min_col=column,
                max_col=column,
                min_row=1,
                max_row=comparison.max_row,
            ),
            titles_from_data=True,
        )
    chart.set_categories(
        Reference(comparison, min_col=1, min_row=2, max_row=comparison.max_row)
    )
    comparison.add_chart(chart, "J2")
    workbook.save(path)
    return path


def main():
    tabel = {
        "Kualitas Data": baca("kualitas_data"),
        "Tren Bulanan": baca("tren_bulanan"),
        "Kategori": baca("top_kategori"),
        "Subkategori": baca("top_subkategori"),
        "Merek": baca("top_brand"),
        "Per Jam": baca("per_jam"),
        "Per Hari": baca("per_hari"),
        "Segmen RFM": baca("segmen_pelanggan"),
    }

    perbandingan = buat_perbandingan()
    csv_path = tulis_csv_perbandingan(perbandingan)

    bulanan = tabel["Tren Bulanan"]
    grafik(
        "1_tren_bulanan",
        bulanan.bulan,
        bulanan.pendapatan / 1e6,
        "Pendapatan per bulan",
        "Juta satuan harga dataset",
    )
    subkategori = tabel["Subkategori"].head(10)
    grafik(
        "2_subkategori",
        list(subkategori.category_code),
        list(subkategori.pendapatan / 1e6),
        "10 subkategori teratas",
        "Juta satuan harga dataset",
        True,
    )
    merek = tabel["Merek"].head(10)
    grafik(
        "3_brand",
        list(merek.brand.str.title()),
        list(merek.pendapatan / 1e6),
        "10 merek teratas",
        "Juta satuan harga dataset",
        True,
    )
    per_jam = tabel["Per Jam"]
    grafik(
        "4_jam",
        per_jam.jam.astype(str),
        per_jam.pesanan,
        "Pesanan per jam (UTC)",
        "Pesanan",
    )
    per_hari = tabel["Per Hari"].sort_values("no_hari")
    grafik(
        "5_hari",
        [HARI[int(index)] for index in per_hari.no_hari],
        per_hari.pendapatan / 1e6,
        "Pendapatan per hari",
        "Juta satuan harga dataset",
    )
    segmen = tabel["Segmen RFM"]
    grafik(
        "6_segmen",
        "Klaster " + segmen.klaster.astype(str),
        segmen.persen_pendapatan,
        "Kontribusi pendapatan per klaster (pelanggan ber-ID)",
        "Persen",
    )

    kategori = tabel["Kategori"]
    subkategori = tabel["Subkategori"].copy()
    merek_excel = tabel["Merek"].copy()
    per_hari_excel = per_hari.copy()
    per_hari_excel.insert(
        1, "hari", [HARI[int(index)] for index in per_hari_excel.no_hari]
    )
    workbook_path = tulis_excel(
        {
            **tabel,
            "Kategori": kategori,
            "Subkategori": subkategori,
            "Merek": merek_excel,
            "Per Hari": per_hari_excel,
        },
        perbandingan,
    )

    print(f"Sumber CSV Spark: {SUMBER_CSV}")
    print(f"CSV perbandingan: {csv_path}")
    print(f"Excel: {workbook_path}")
    print(f"Grafik: {os.path.abspath(OUT)}")


if __name__ == "__main__":
    main()
