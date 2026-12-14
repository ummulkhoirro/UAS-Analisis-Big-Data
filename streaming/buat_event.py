"""Membuat 120.000 event JSON Lines (urut waktu, mulai Okt 2020) dari data/kz.csv."""
import csv, json

events = []
with open("data/kz.csv", newline="") as f:
    r = csv.reader(f)
    next(r)
    for row in r:
        if len(row) < 7 or row[0][:7] < "2020-10" or not row[6]:
            continue
        events.append({"id_transaksi": f"{row[1]}-{row[2]}",
                       "waktu": row[0][:19].replace(" ", "T") + "Z",
                       "kategori": row[4].split(".")[0] or "tidak_diketahui",
                       "nilai": float(row[6])})
events.sort(key=lambda e: e["waktu"])
with open("data/events.jsonl", "w") as f:
    for e in events[:120000]:
        f.write(json.dumps(e) + "\n")
print(len(events[:120000]), "event ditulis ke data/events.jsonl")
