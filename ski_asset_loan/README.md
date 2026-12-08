# ski_asset_loan: Peminjaman Aset Kantor (Odoo 19 Community)

Modul untuk mencatat aset kantor, pengajuan peminjaman, pengembalian, dan denda keterlambatan.

## Cara install

1. Letakkan folder `ski_asset_loan` di salah satu direktori `addons_path`.
2. Install lewat UI (Apps → Update Apps List → cari "Peminjaman Aset Kantor" → Activate), atau lewat CLI:

   ```bash
   ./odoo-bin -c odoo.conf -d <database> -i ski_asset_loan --stop-after-init
   # dengan data demo (kategori, 5 aset, 3 peminjaman):
   ./odoo-bin -c odoo.conf -d <database> --with-demo -i ski_asset_loan --stop-after-init
   ```

3. Beri user group **Aset / User** atau **Aset / Administrator** (Settings → Users → bagian *Human Resources → Aset*).
   `admin` dan `OdooBot` otomatis menjadi Administrator.

Dependensi: `base`, `mail` (untuk chatter). Laporan PDF memerlukan `wkhtmltopdf`.

### Menjalankan test

```bash
./odoo-bin -c odoo.conf -d <database_test> -i ski_asset_loan --test-tags /ski_asset_loan --stop-after-init
```

Ada 12 test di `tests/test_asset_loan.py`: penomoran, tanggal WIB, kode unik, aturan tanggal, alur
konfirmasi/kembali/denda, satu peminjaman aktif per aset, batal, status manual, aturan rusak,
hak akses, dan total denda saat group by.

## Struktur

| Path | Isi |
|---|---|
| `models/models.py` | `ski.asset.category`, `ski.asset`, `ski.asset.loan` |
| `security/security.xml` | Privilege, group User/Administrator, record rule |
| `security/ir.model.access.csv` | ACL |
| `data/data.xml` | Sequence `PINJ/%(range_year)s/0001` dan cron harian |
| `views/views.xml` | List/form/search, action, menu |
| `views/templates.xml` | Laporan PDF *Bukti Peminjaman* |
| `demo/demo.xml` | Data demo |
| `tests/` | Unit test |
| `doc/screenshots/`, `doc/*.pdf` | Bukti modul terinstall dan berjalan |
| `doc/FSD_ski_asset_loan.md` / `.pdf` | Functional Specification Document + panduan penggunaan (gambar di `doc/fsd/`) |

Struktur file mengikuti hasil scaffold yang sudah ada (file dimodifikasi, tidak dihapus).
`controllers/controllers.py` dibiarkan seperti dari scaffold (kosong/komentar) karena modul tidak
membutuhkan route HTTP.

## Asumsi dan keputusan teknis

### Status & alur
- **Status aset tidak bisa diubah manual.** Field `state` `readonly` di view, dan `write()`/`create()`
  menolak perubahan `state` kecuali melalui method internal `_set_state()` (dipakai tombol dan alur
  peminjaman). Dengan begitu aturan tidak bisa diakali lewat import/RPC.
- Hal yang sama untuk peminjaman: `state` dan `date_return` hanya berubah lewat tombol
  (`action_confirm`, `action_return`, `action_cancel`) atau cron.
- **Pengecekan "aset Tersedia" dilakukan saat Konfirmasi Pinjam**, bukan saat Draft dibuat. Draft hanya
  pengajuan, jadi beberapa karyawan boleh mengajukan aset yang sama; admin yang memutuskan. Dropdown
  aset di form tetap hanya menampilkan aset Tersedia.
- **Satu peminjaman aktif per aset** dijaga dua lapis: pengecekan di `action_confirm` (pesan jelas) dan
  `UniqueIndex` parsial PostgreSQL `(asset_id) WHERE state IN ('borrowed','late')`. Index ini mencegah
  race condition jika dua admin mengonfirmasi bersamaan.
- Jika admin mengonfirmasi peminjaman yang batas kembalinya sudah lewat, status langsung **Terlambat**.
- **Batalkan** boleh dilakukan pemilik pengajuan maupun admin, hanya saat Draft.
- **Rusak:** hanya dari status Tersedia (tidak sedang dipinjam). **Set Tersedia** hanya dari Rusak.
  Keduanya khusus Administrator.

### Perubahan & penghapusan
- Dikembalikan/Dibatalkan: tidak bisa diubah sama sekali (kecuali pesan chatter) dan tidak bisa dihapus.
- Tambahan saya: peminjaman **Dipinjam/Terlambat juga tidak bisa dihapus**, serta peminjam, aset, dan
  tanggal pinjamnya dikunci. Kalau tidak, aset bisa tertinggal berstatus "Dipinjam" tanpa peminjaman.
  Batas kembali masih bisa diubah (perpanjangan) oleh Administrator selama tetap ≤ 7 hari dari tanggal pinjam.
  Karyawan hanya bisa mengubah pengajuannya selama masih Draft.
- Jadi yang bisa dihapus hanya Draft.

### Tanggal (WIB)
- Semua "hari ini" (default tanggal pinjam, tanggal kembali, perhitungan denda, cron) memakai
  `Asia/Jakarta`, tidak bergantung pada timezone user/server (helper `_today_wib`).
- Nomor `PINJ/YYYY/NNNN` memakai `ir.sequence` dengan date range per tahun, `sequence_date` = hari ini
  WIB saat dibuat. Nomor reset ke 0001 setiap tahun.
- Cron berjalan harian pukul 17:05 UTC = **00:05 WIB**.

### Denda
- `late_days = max(0, (tanggal_kembali atau hari_ini) - batas_kembali)`, `fine_amount = late_days × 10.000`.
  Contoh spesifikasi: batas 10 Maret, kembali 13 Maret → 3 hari → Rp 30.000 (ada di test).
- Denda hanya untuk Dipinjam/Terlambat/Dikembalikan; Draft dan Dibatalkan = 0.
- `late_days` dan `fine_amount` adalah **computed stored** agar bisa dijumlahkan di list view dan saat
  group by (field non-stored tidak bisa diagregasi). Karena nilainya bergantung pada "hari ini", cron
  harian juga menghitung ulang denda semua peminjaman aktif. Akibatnya, nilai denda peminjaman aktif
  diperbarui sekali sehari (saat cron), dan saat dikembalikan nilainya final.
- Tarif Rp 10.000 dan maksimal 7 hari ditaruh sebagai konstanta di `models/models.py`
  (`FINE_PER_DAY`, `MAX_LOAN_DAYS`). Spesifikasi tidak meminta bisa dikonfigurasi.
- **Mata uang:** denda dicatat dalam mata uang perusahaan (`company_id.currency_id`). Angka 10.000
  diasumsikan dalam Rupiah, jadi perusahaan sebaiknya memakai IDR. Data demo mengaktifkan IDR dan
  menjadikannya mata uang perusahaan utama.

### Hak akses
- Group dibuat dengan `res.groups.privilege` (cara Odoo 19); Administrator meng-imply User.
- **Aset / User:** read-only pada aset dan kategori. CRUD peminjaman dibatasi record rule
  `user_id = user`, sehingga hanya melihat miliknya dan tidak bisa membuat pengajuan atas nama orang lain
  (record rule juga berlaku saat create). Di form, field Peminjam readonly untuk user biasa.
- **Aset / Administrator:** akses penuh, record rule `[(1,'=',1)]`.
- Tombol Konfirmasi/Kembalikan/Rusak disembunyikan dengan `groups=`, dan method-nya juga mengecek group
  di server (`AccessError`), karena menyembunyikan tombol saja tidak cukup.
- Ada record rule global multi-company pada peminjaman.

### Tampilan
- Menu: **Aset Kantor** → Peminjaman, Aset, Konfigurasi → Kategori.
- List peminjaman: nomor, peminjam, aset, tanggal pinjam, batas kembali, status, denda (dengan total, juga
  per grup). Baris Terlambat berwarna merah.
- Search: filter Peminjaman Saya, Terlambat (plus Draft/Dipinjam/Dikembalikan), group by Peminjam, Aset,
  Status.
- Form aset: smart button jumlah peminjaman yang membuka riwayatnya, plus tab riwayat.
- Nilai tambah: chatter dengan tracking di form peminjaman, dan laporan PDF *Bukti Peminjaman*
  (menu Print).

## Bukti

Screenshot ada di `doc/screenshots/` (diambil dari database dengan data demo):

| File | Isi |
|---|---|
| `01_menu_aset_kantor.png` | App Aset Kantor terpasang |
| `02_list_peminjaman_admin.png` | List peminjaman + total denda |
| `03_list_groupby_peminjam.png` | Group by peminjam dengan subtotal denda |
| `04_form_peminjaman_terlambat_admin.png` | Form Terlambat, tombol Kembalikan, chatter |
| `05_form_peminjaman_draft_admin.png` | Form Draft, tombol Konfirmasi/Batalkan |
| `06_form_aset_smart_button.png` | Form aset dengan smart button |
| `07_list_aset.png`, `08_kategori.png` | Master aset & kategori |
| `09_list_peminjaman_user_demo.png` | User biasa hanya melihat peminjamannya |
| `10_form_peminjaman_user_demo.png` | User biasa tanpa tombol Konfirmasi/Kembalikan |
| `11_laporan_pdf.png`, `doc/bukti_peminjaman_PINJ-2026-0002.pdf` | Laporan PDF |
