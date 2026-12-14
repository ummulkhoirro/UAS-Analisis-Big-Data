#!/bin/bash
# Mapper: kategori_utama <TAB> 1 <TAB> harga  (menangani baris yang hanya 6 kolom)
awk -F',' '{ sub(/\r$/,"") } $1!="event_time"{
  if (NF==6) { cat="tidak_diketahui"; price=$5 }
  else { price=$7; split($5,a,"."); cat=(a[1]=="" ? "tidak_diketahui" : a[1]) }
  if (price+0>0) print cat "\t1\t" price }'
