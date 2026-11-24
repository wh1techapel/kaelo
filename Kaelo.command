#!/bin/bash
# Menjalankan Kaelo di macOS. Klik dua kali file ini di Finder (lihat MAC.md).
# Terminal terbuka sendiri, dan izin Perekaman Layar memang diberikan ke Terminal.

cd "$(dirname "$0")" || exit 1

if [ ! -x .venv/bin/python ]; then
  echo "Kaelo belum terpasang di folder ini: .venv tidak ada."
  echo "Ikuti langkah 1 sampai 3 di MAC.md, lalu klik dua kali file ini lagi."
  read -r -p "Tekan Enter untuk menutup."
  exit 1
fi

PYTHONPATH=src exec .venv/bin/python -m kaelo.main "$@"
