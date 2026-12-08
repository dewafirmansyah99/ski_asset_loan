{
    'name': 'Peminjaman Aset Kantor',
    'summary': 'Pencatatan aset kantor, peminjaman, pengembalian, dan denda keterlambatan',
    'description': """
Modul peminjaman aset kantor (laptop, proyektor, kamera, alat ukur).

* Master kategori dan aset
* Pengajuan, konfirmasi, pengembalian, dan pembatalan peminjaman
* Denda keterlambatan Rp 10.000 per hari
* Cron harian penanda peminjaman Terlambat
* Laporan PDF bukti peminjaman
    """,
    'author': 'SKI',
    'category': 'Human Resources',
    'version': '19.0.1.0.0',
    'license': 'LGPL-3',
    'depends': ['base', 'mail'],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'data/data.xml',
        'views/views.xml',
        'views/templates.xml',
    ],
    'demo': [
        'demo/demo.xml',
    ],
    'application': True,
    'installable': True,
}
