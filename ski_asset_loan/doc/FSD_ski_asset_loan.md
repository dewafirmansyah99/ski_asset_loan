# Functional Specification Document (FSD)
# Modul Peminjaman Aset Kantor (`ski_asset_loan`)

| Item | Keterangan |
|---|---|
| Nama modul | `ski_asset_loan` (Peminjaman Aset Kantor) |
| Platform | Odoo 19 Community |
| Versi modul | 19.0.1.0.0 |
| Dependensi | `base`, `mail` |
| Pengguna | Karyawan (Aset / User), Administrator Aset (Aset / Administrator) |

---

## 1. Pendahuluan

### 1.1 Latar belakang
Perusahaan memiliki aset kantor seperti laptop, proyektor, kamera, dan alat ukur yang sering dipinjam
karyawan. Pencatatan peminjaman dengan Excel menimbulkan tiga masalah: satu aset tercatat dipinjam dua
orang sekaligus, aset tidak dikembalikan tepat waktu, dan riwayat peminjaman tidak tersedia.

### 1.2 Tujuan
Modul ini mencatat aset, pengajuan peminjaman, pengembalian, dan denda keterlambatan di Odoo, dengan
aturan yang dijaga sistem (bukan disiplin pengguna).

### 1.3 Ruang lingkup
- Master data kategori aset dan aset.
- Pengajuan peminjaman oleh karyawan, persetujuan dan pengembalian oleh administrator.
- Perhitungan denda keterlambatan otomatis.
- Proses harian otomatis untuk menandai peminjaman terlambat.
- Hak akses dua level.
- Laporan PDF bukti peminjaman.

Di luar ruang lingkup: integrasi dengan modul Akuntansi (penagihan denda), modul Inventory/Asset
akuntansi, dan notifikasi email otomatis.

---

## 2. Peran dan hak akses

| Kemampuan | Aset / User (karyawan) | Aset / Administrator |
|---|:---:|:---:|
| Melihat daftar aset dan kategori | Ya | Ya |
| Membuat / mengubah / menghapus aset dan kategori | Tidak | Ya |
| Membuat pengajuan peminjaman | Ya, hanya atas nama sendiri | Ya, atas nama siapa pun |
| Melihat peminjaman | Hanya miliknya | Semua |
| Batalkan pengajuan (Draft) | Ya (miliknya) | Ya |
| Konfirmasi Pinjam | Tidak | Ya |
| Kembalikan | Tidak | Ya |
| Tandai aset Rusak / Set Tersedia | Tidak | Ya |

Pengaturan group dilakukan oleh admin Odoo di **Settings → Users & Companies → Users**, pilih user,
tab **Access Rights**, bagian **Human Resources → Aset**, pilih *User* atau *Administrator*.
User `admin` otomatis menjadi Administrator Aset saat modul diinstall.

![Pengaturan hak akses user](fsd/02_hak_akses_user.png)

*Gambar 1. Field "Aset" pada form user untuk memilih level akses.*

---

## 3. Alur proses bisnis

### 3.1 Siklus status peminjaman

```
                 Konfirmasi Pinjam (Admin)               Kembalikan (Admin)
   [Draft] ─────────────────────────────▶ [Dipinjam] ─────────────────────▶ [Dikembalikan]
      │                                       │                                    ▲
      │ Batalkan                              │ Cron harian:                       │
      ▼                                       │ lewat batas kembali                │ Kembalikan (Admin)
 [Dibatalkan]                                 ▼                                    │
                                         [Terlambat] ──────────────────────────────┘
```

| Status | Arti | Status aset |
|---|---|---|
| Draft | Pengajuan dibuat karyawan, belum disetujui | Tidak berubah |
| Dipinjam | Disetujui admin, aset diserahkan | Dipinjam |
| Terlambat | Masih dipinjam dan sudah lewat batas kembali | Dipinjam |
| Dikembalikan | Aset sudah diterima kembali | Tersedia |
| Dibatalkan | Pengajuan dibatalkan sebelum disetujui | Tidak berubah |

### 3.2 Siklus status aset

```
              Konfirmasi Pinjam                Tandai Rusak (Admin, hanya jika Tersedia)
 [Tersedia] ───────────────────▶ [Dipinjam]    [Tersedia] ─────────────────────▶ [Rusak]
      ▲                              │              ▲                               │
      └──────── Kembalikan ──────────┘              └──── Set Tersedia (Admin) ─────┘
```

Status aset tidak bisa diubah manual dari form. Status hanya berubah lewat tombol di atas.

### 3.3 Alur kerja singkat
1. Administrator menyiapkan kategori dan aset (sekali di awal).
2. Karyawan membuat pengajuan peminjaman (status Draft).
3. Administrator menyerahkan aset dan menekan **Konfirmasi Pinjam** (status Dipinjam).
4. Setiap hari pukul 00:05 WIB sistem menandai peminjaman yang lewat batas kembali menjadi **Terlambat**
   dan memperbarui denda.
5. Saat aset dikembalikan, administrator menekan **Kembalikan**. Tanggal kembali dan denda final tercatat.
6. Bila perlu, administrator mencetak **Bukti Peminjaman** (PDF).

---

## 4. Navigasi menu

Setelah modul terinstall, muncul aplikasi **Aset Kantor** di halaman utama.

![Aplikasi Aset Kantor](fsd/01_home_app.png)

*Gambar 2. Icon aplikasi Aset Kantor.*

| Menu | Fungsi | Akses |
|---|---|---|
| Aset Kantor → Peminjaman | Daftar dan form peminjaman | User, Administrator |
| Aset Kantor → Aset | Master aset | User (lihat), Administrator |
| Aset Kantor → Konfigurasi → Kategori | Master kategori | User (lihat), Administrator |

---

## 5. Spesifikasi fungsional dan panduan penggunaan

### FR-01 Kelola Kategori Aset

**Pengguna:** Administrator
**Menu:** Aset Kantor → Konfigurasi → Kategori

Langkah:
1. Klik **New**. Baris baru muncul langsung di daftar (editable list).
2. Isi **Nama** (wajib), misalnya *Laptop*, *Proyektor*, *Kamera*.
3. Klik di luar baris atau tekan Enter untuk menyimpan.

![Daftar kategori](fsd/03_kategori_list.png)

*Gambar 3. Daftar kategori aset.*

| Field | Tipe | Wajib | Keterangan |
|---|---|:---:|---|
| Nama (`name`) | Char | Ya | Nama kategori |

---

### FR-02 Kelola Aset

**Pengguna:** Administrator (karyawan hanya bisa melihat)
**Menu:** Aset Kantor → Aset

Langkah membuat aset:
1. Klik **New**.
2. Isi **Nama** dan **Kode** (keduanya wajib). Kode harus unik, misalnya *AST-0001*.
3. Pilih **Kategori**.
4. Isi **Catatan Kondisi** bila perlu (kelengkapan, kondisi fisik).
5. Klik ikon simpan (awan). Status otomatis **Tersedia**.

![Form aset baru](fsd/04_aset_baru.png)

*Gambar 4. Form aset baru. Status bar Tersedia / Dipinjam / Rusak tidak bisa diklik.*

![Daftar aset](fsd/05_aset_list.png)

*Gambar 5. Daftar aset dengan status berwarna. Bisa difilter Tersedia/Dipinjam/Rusak dan dikelompokkan per kategori.*

| Field | Tipe | Wajib | Keterangan |
|---|---|:---:|---|
| Nama (`name`) | Char | Ya | Nama aset |
| Kode (`code`) | Char | Ya | Unik di seluruh sistem |
| Kategori (`category_id`) | Many2one | Tidak | Ke Kategori Aset |
| Status (`state`) | Selection | – | Tersedia / Dipinjam / Rusak. Default Tersedia, read-only |
| Riwayat Peminjaman (`loan_ids`) | One2many | – | Daftar peminjaman aset ini |
| Catatan Kondisi (`note`) | Text | Tidak | Kondisi aset |

---

### FR-03 Tandai Aset Rusak dan Kembalikan ke Tersedia

**Pengguna:** Administrator
**Lokasi:** form aset

Langkah menandai rusak:
1. Buka aset berstatus **Tersedia**.
2. Klik **Tandai Rusak**, lalu **Ok** pada dialog konfirmasi.
3. Status menjadi **Rusak**. Aset tidak bisa dikonfirmasi untuk dipinjam selama Rusak.

![Form aset](fsd/06_aset_form.png)

*Gambar 6. Form aset Tersedia dengan tombol Tandai Rusak.*

![Konfirmasi tandai rusak](fsd/07_aset_konfirmasi_rusak.png)

*Gambar 7. Dialog konfirmasi sebelum aset ditandai Rusak.*

![Aset rusak](fsd/08_aset_rusak.png)

*Gambar 8. Aset berstatus Rusak dengan tombol Set Tersedia.*

Langkah mengembalikan ke Tersedia: buka aset Rusak, klik **Set Tersedia**.

Aturan:
- Tombol **Tandai Rusak** hanya muncul untuk aset Tersedia. Aset yang sedang dipinjam tidak bisa ditandai Rusak.
- Tombol **Set Tersedia** hanya muncul untuk aset Rusak.

---

### FR-04 Riwayat Peminjaman Aset (smart button)

**Pengguna:** Administrator, User
**Lokasi:** form aset

Di kanan atas form aset terdapat tombol **Peminjaman** dengan jumlah peminjaman aset tersebut. Klik tombol
untuk membuka daftar riwayat peminjaman aset itu. Riwayat yang sama juga ada di tab **Riwayat Peminjaman**.

![Smart button peminjaman](fsd/22_aset_smart_button.png)

*Gambar 9. Smart button "Peminjaman" pada form aset.*

![Riwayat peminjaman aset](fsd/23_riwayat_peminjaman_aset.png)

*Gambar 10. Daftar riwayat peminjaman setelah smart button diklik.*

Catatan: karyawan hanya melihat jumlah dan riwayat peminjaman miliknya sendiri.

---

### FR-05 Membuat Pengajuan Peminjaman

**Pengguna:** Karyawan (User) atau Administrator
**Menu:** Aset Kantor → Peminjaman

Langkah:
1. Klik **New**.
2. **Peminjam** terisi otomatis dengan user yang login. Karyawan tidak bisa mengubahnya. Administrator
   bisa memilih karyawan lain.
3. Pilih **Aset**. Pilihan hanya menampilkan aset berstatus Tersedia.
4. **Tanggal Pinjam** terisi hari ini (WIB). **Batas Kembali** otomatis terisi tanggal pinjam + 7 hari dan
   bisa dimajukan.
5. Isi **Keperluan**.
6. Klik simpan. Nomor otomatis terbentuk, contoh **PINJ/2026/0020**, dan status **Draft**.

![Form pengajuan baru](fsd/10_user_form_pengajuan_baru.png)

*Gambar 11. Form pengajuan baru oleh karyawan. Peminjam dan tanggal terisi otomatis.*

![Pengajuan tersimpan sebagai Draft](fsd/11_user_form_draft.png)

*Gambar 12. Pengajuan tersimpan (Draft). Karyawan hanya melihat tombol Batalkan, tanpa Konfirmasi Pinjam.*

![Daftar peminjaman karyawan](fsd/09_user_list_peminjaman.png)

*Gambar 13. Karyawan hanya melihat peminjaman miliknya.*

| Field | Tipe | Wajib | Keterangan |
|---|---|:---:|---|
| Nomor (`name`) | Char | – | Otomatis `PINJ/<tahun>/<4 digit>`, tahun mengikuti tanggal pembuatan |
| Peminjam (`user_id`) | Many2one res.users | Ya | Default user login |
| Aset (`asset_id`) | Many2one | Ya | Aset yang dipinjam |
| Tanggal Pinjam (`date_borrow`) | Date | Ya | Default hari ini (WIB) |
| Batas Kembali (`date_due`) | Date | Ya | ≥ tanggal pinjam, maksimal +7 hari |
| Tanggal Kembali (`date_return`) | Date | – | Terisi otomatis saat Kembalikan |
| Status (`state`) | Selection | – | Draft / Dipinjam / Dikembalikan / Terlambat / Dibatalkan |
| Hari Terlambat (`late_days`) | Integer | – | Dihitung otomatis |
| Denda (`fine_amount`) | Monetary | – | Dihitung otomatis, mata uang perusahaan |
| Keperluan (`notes`) | Text | Tidak | Tujuan peminjaman |

Validasi tanggal: jika batas kembali lebih dari 7 hari dari tanggal pinjam (atau sebelum tanggal pinjam),
sistem menolak penyimpanan.

![Error batas kembali](fsd/14_error_batas_kembali.png)

*Gambar 14. Pesan error saat batas kembali melebihi 7 hari.*

---

### FR-06 Konfirmasi Pinjam

**Pengguna:** Administrator
**Kondisi:** peminjaman berstatus Draft

Langkah:
1. Buka menu **Peminjaman**. Administrator melihat semua peminjaman.
2. Buka pengajuan Draft.
3. Serahkan aset ke peminjam, lalu klik **Konfirmasi Pinjam**.
4. Status peminjaman menjadi **Dipinjam** dan status aset menjadi **Dipinjam**. Perubahan tercatat di chatter.

![Daftar peminjaman admin](fsd/12_admin_list_peminjaman.png)

*Gambar 15. Administrator melihat semua peminjaman. Baris Terlambat berwarna merah, total denda di bawah kolom Denda.*

![Form draft admin](fsd/13_admin_form_draft.png)

*Gambar 16. Pengajuan Draft dilihat administrator: tombol Konfirmasi Pinjam dan Batalkan.*

![Setelah konfirmasi](fsd/15_admin_form_dipinjam.png)

*Gambar 17. Setelah Konfirmasi Pinjam: status Dipinjam, tombol Kembalikan, chatter mencatat Draft → Dipinjam.*

Aturan:
- Hanya aset berstatus **Tersedia** yang bisa dikonfirmasi.
- Satu aset tidak boleh punya lebih dari satu peminjaman aktif (Dipinjam/Terlambat).
- Jika batas kembali sudah lewat saat dikonfirmasi, status langsung **Terlambat**.

![Error aset tidak tersedia](fsd/16_error_aset_tidak_tersedia.png)

*Gambar 18. Konfirmasi ditolak karena aset sedang dipinjam peminjaman lain.*

---

### FR-07 Kembalikan Aset

**Pengguna:** Administrator
**Kondisi:** peminjaman berstatus Dipinjam atau Terlambat

Langkah:
1. Terima aset dari peminjam dan periksa kondisinya.
2. Buka peminjaman, klik **Kembalikan**.
3. Status menjadi **Dikembalikan**, **Tanggal Kembali** terisi hari ini (WIB), status aset kembali
   **Tersedia**, dan denda final tercatat.
4. Jika aset ternyata rusak, buka form aset lalu klik **Tandai Rusak** (FR-03).

![Peminjaman terlambat](fsd/17_admin_form_terlambat.png)

*Gambar 19. Peminjaman Terlambat (ada pita merah "Terlambat"). Tombol Kembalikan tetap tersedia.*

![Setelah dikembalikan](fsd/18_admin_form_dikembalikan.png)

*Gambar 20. Setelah dikembalikan: batas 3 Des, kembali 8 Des, terlambat 5 hari, denda Rp 50.000. Form menjadi read-only.*

---

### FR-08 Batalkan Pengajuan

**Pengguna:** pemilik pengajuan atau Administrator
**Kondisi:** hanya status Draft

Langkah: buka pengajuan Draft, klik **Batalkan**, lalu **Ok**. Status menjadi **Dibatalkan** dan form
menjadi read-only.

---

### FR-09 Perhitungan Denda Keterlambatan

| Parameter | Nilai |
|---|---|
| Tarif | Rp 10.000 per hari |
| Mulai dihitung | Hari setelah batas kembali |
| Sampai | Tanggal kembali, atau hari ini (WIB) jika belum kembali |
| Rumus | `hari_terlambat = max(0, tanggal_akhir − batas_kembali)`; `denda = hari_terlambat × 10.000` |
| Berlaku untuk | Dipinjam, Terlambat, Dikembalikan (Draft dan Dibatalkan selalu 0) |

Contoh: batas kembali 10 Maret, dikembalikan 13 Maret → 3 hari → **Rp 30.000**.

Denda peminjaman yang masih berjalan diperbarui setiap hari oleh proses otomatis (FR-11). Saat
dikembalikan, denda dihitung ulang dan menjadi final.

---

### FR-10 Daftar, Pencarian, Filter, dan Group By Peminjaman

**Menu:** Aset Kantor → Peminjaman

Kolom list: Nomor, Peminjam, Aset, Tanggal Pinjam, Batas Kembali, Status, Denda. Kolom tambahan
(Tanggal Kembali, Hari Terlambat) bisa ditampilkan lewat ikon pengaturan kolom di kanan header.

Pencarian (klik panah di kotak Search):

| Jenis | Pilihan |
|---|---|
| Filter | Peminjaman Saya, Draft, Dipinjam, **Terlambat**, Dikembalikan, Tanggal Pinjam |
| Group By | **Peminjam**, **Aset**, Status |
| Cari teks | Nomor, Peminjam, Aset |

![Filter terlambat](fsd/20_filter_terlambat.png)

*Gambar 21. Filter Terlambat.*

![Group by peminjam](fsd/21_groupby_peminjam.png)

*Gambar 22. Group by Peminjam. Total denda tampil per peminjam dan total keseluruhan.*

---

### FR-11 Proses Otomatis Harian (Scheduled Action)

| Item | Nilai |
|---|---|
| Nama | Peminjaman Aset: Tandai Terlambat & Hitung Denda |
| Jadwal | Setiap 1 hari, pukul 00:05 WIB (17:05 UTC) |
| Proses | 1) Peminjaman **Dipinjam** dengan batas kembali < hari ini (WIB) diubah menjadi **Terlambat**. 2) Hari terlambat dan denda semua peminjaman aktif dihitung ulang. |

Untuk melihat atau menjalankan manual: aktifkan *Developer Mode*, buka **Settings → Technical → Automation →
Scheduled Actions**, cari "Peminjaman Aset", klik **Run Manually**.

![Scheduled action](fsd/24_cron.png)

*Gambar 23. Scheduled action harian.*

---

### FR-12 Laporan PDF Bukti Peminjaman

**Pengguna:** Administrator, User (untuk peminjaman miliknya)

Langkah:
1. Buka peminjaman.
2. Klik ikon roda gigi di samping nomor peminjaman, pilih **Bukti Peminjaman**.
3. PDF terunduh berisi data peminjam, tanggal, aset, hari terlambat, denda, keperluan, dan kolom tanda tangan.

Laporan juga bisa dicetak sekaligus untuk banyak peminjaman dari list view (centang baris → Print).

![Menu print](fsd/19_menu_print.png)

*Gambar 24. Menu Bukti Peminjaman pada form.*

![Laporan PDF](fsd/25_laporan_pdf.png)

*Gambar 25. Contoh laporan PDF Bukti Peminjaman.*

---

### FR-13 Riwayat Perubahan (Chatter)

Form peminjaman memiliki chatter di sisi kanan. Sistem mencatat otomatis perubahan Peminjam, Aset,
Tanggal Pinjam, Batas Kembali, Tanggal Kembali, dan Status beserta user dan waktunya (lihat Gambar 17 dan 20).
Pengguna juga bisa mengirim pesan, membuat catatan internal, dan menjadwalkan aktivitas.

---

## 6. Aturan bisnis dan validasi

| Kode | Aturan | Penegakan di sistem | Pesan ke pengguna |
|---|---|---|---|
| BR-01 | Kode aset unik | Constraint database `UNIQUE(code)` | "Kode aset harus unik." |
| BR-02 | Status aset tidak bisa diubah manual | Field read-only; server menolak perubahan langsung | "Status aset tidak dapat diubah manual." |
| BR-03 | Hanya aset Tersedia yang bisa dipinjam | Dicek saat Konfirmasi Pinjam | "Aset "…" berstatus … sehingga tidak dapat dipinjam." |
| BR-04 | Maksimal satu peminjaman aktif per aset | Dicek saat konfirmasi + unique index database parsial | "Aset "…" sudah memiliki peminjaman aktif." |
| BR-05 | Batas kembali ≥ tanggal pinjam | Constraint | "Batas kembali tidak boleh sebelum tanggal pinjam." |
| BR-06 | Batas kembali ≤ tanggal pinjam + 7 hari | Constraint | "Batas kembali maksimal 7 hari dari tanggal pinjam." |
| BR-07 | Denda Rp 10.000/hari | Field terhitung otomatis | – |
| BR-08 | Peminjaman lewat batas otomatis Terlambat | Scheduled action harian | – |
| BR-09 | Aset Rusak hanya jika tidak dipinjam | Tombol hanya untuk aset Tersedia; dicek di server | "Aset "…" sedang dipinjam sehingga tidak dapat ditandai Rusak." |
| BR-10 | Batalkan hanya untuk Draft | Tombol hanya di Draft; dicek di server | "Hanya peminjaman Draft yang dapat dibatalkan." |
| BR-11 | Dikembalikan / Dibatalkan tidak bisa diubah atau dihapus | Form read-only; server menolak write/unlink | "Peminjaman … yang sudah Dikembalikan atau Dibatalkan tidak dapat diubah." |
| BR-12 | Hanya Draft yang bisa dihapus | Server menolak unlink | "Hanya peminjaman berstatus Draft yang dapat dihapus." |
| BR-13 | Peminjaman aktif: peminjam, aset, tanggal pinjam terkunci | Form read-only; server menolak | "Peminjam, aset, dan tanggal pinjam … tidak dapat diubah." |
| BR-13a | Setelah dikonfirmasi, karyawan tidak bisa mengubah peminjaman (hanya Administrator yang bisa memperpanjang batas kembali) | Form read-only untuk karyawan; server menolak | "Peminjaman … sudah diproses dan hanya dapat diubah oleh Administrator Aset." |
| BR-14 | Tanggal mengikuti WIB | Semua "hari ini" memakai zona Asia/Jakarta | – |
| BR-15 | Konfirmasi, Kembalikan, Rusak hanya Administrator | Tombol disembunyikan + dicek di server | "Hanya Administrator Aset yang dapat melakukan aksi ini." |
| BR-16 | Karyawan hanya melihat & membuat peminjaman miliknya | Record rule `user_id = user` | Akses ditolak |

Catatan: menu roda gigi Odoo tetap menampilkan **Delete** pada peminjaman non-Draft. Jika diklik,
sistem menolak dengan pesan BR-12.

---

## 7. Model data

```
ski.asset.category (Kategori)
        1
        │
        * 
ski.asset (Aset) 1 ──────────── * ski.asset.loan (Peminjaman) * ──── 1 res.users (Peminjam)
                                              * ──── 1 res.company (mata uang denda)
```

| Model | Deskripsi | Fitur tambahan |
|---|---|---|
| `ski.asset.category` | Kategori aset | – |
| `ski.asset` | Aset kantor | Smart button jumlah peminjaman |
| `ski.asset.loan` | Transaksi peminjaman | Chatter, tracking, sequence, laporan PDF |

---

## 8. Asumsi

1. Pengecekan "aset Tersedia" dilakukan saat **Konfirmasi Pinjam**, bukan saat pengajuan dibuat. Beberapa
   karyawan boleh mengajukan aset yang sama; administrator yang memutuskan.
2. Denda dicatat dalam mata uang perusahaan. Tarif 10.000 diasumsikan Rupiah, sehingga perusahaan sebaiknya
   memakai IDR.
3. Denda peminjaman yang masih berjalan diperbarui sekali sehari (saat proses otomatis), bukan real-time.
4. Nomor peminjaman di-reset ke 0001 setiap tahun. Nomor bisa melompat jika ada pembuatan yang gagal/dibatalkan.
5. Perpanjangan hanya dilakukan Administrator dengan mengubah **Batas Kembali** selama peminjaman berjalan, tetap
   maksimal 7 hari dari tanggal pinjam. Karyawan hanya bisa mengubah pengajuannya selama masih Draft.
6. Denda hanya dicatat; penagihan atau pemotongan gaji di luar ruang lingkup modul.
