#!/bin/bash
# Reducer: jumlah item dan total harga per kategori
awk -F'\t' '$1!=k{ if(NR>1) printf "%s\t%d\t%.2f\n",k,n,s; k=$1; n=0; s=0 }
  {n+=$2; s+=$3} END{ if(NR>0) printf "%s\t%d\t%.2f\n",k,n,s }'
