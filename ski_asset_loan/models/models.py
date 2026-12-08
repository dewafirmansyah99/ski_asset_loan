from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

#: Zona waktu acuan "hari ini" (spesifikasi: tanggal mengikuti WIB).
WIB_TZ = 'Asia/Jakarta'
#: Denda keterlambatan per hari, dalam mata uang perusahaan.
FINE_PER_DAY = 10000
#: Lama pinjam maksimal (hari) dihitung dari tanggal pinjam.
MAX_LOAN_DAYS = 7
#: Status peminjaman yang dianggap "aktif" (aset sedang di tangan peminjam).
ACTIVE_LOAN_STATES = ('borrowed', 'late')
#: Status final: peminjaman tidak bisa diubah / dihapus lagi.
LOCKED_LOAN_STATES = ('returned', 'cancel')

ADMIN_GROUP = 'ski_asset_loan.group_ski_asset_admin'


def _today_wib(env):
    """Tanggal hari ini menurut WIB, tidak bergantung pada timezone user/server."""
    return fields.Date.context_today(env['res.users'].with_context(tz=WIB_TZ))


def _check_asset_admin(env):
    if not env.su and not env.user.has_group(ADMIN_GROUP):
        raise AccessError(env._('Hanya Administrator Aset yang dapat melakukan aksi ini.'))


class SkiAssetCategory(models.Model):
    _name = 'ski.asset.category'
    _description = 'Kategori Aset'
    _order = 'name'

    name = fields.Char(string='Nama', required=True)


class SkiAsset(models.Model):
    _name = 'ski.asset'
    _description = 'Aset Kantor'
    _order = 'code'
    _rec_names_search = ['name', 'code']

    name = fields.Char(string='Nama', required=True)
    code = fields.Char(string='Kode', required=True, copy=False)
    category_id = fields.Many2one('ski.asset.category', string='Kategori', index=True)
    state = fields.Selection(
        [('available', 'Tersedia'), ('borrowed', 'Dipinjam'), ('damaged', 'Rusak')],
        string='Status', default='available', required=True, readonly=True, copy=False,
    )
    loan_ids = fields.One2many('ski.asset.loan', 'asset_id', string='Riwayat Peminjaman')
    loan_count = fields.Integer(string='Jumlah Peminjaman', compute='_compute_loan_count')
    note = fields.Text(string='Catatan Kondisi')

    _code_uniq = models.Constraint('UNIQUE(code)', 'Kode aset harus unik.')

    @api.depends('code')
    def _compute_display_name(self):
        for asset in self:
            asset.display_name = f'[{asset.code}] {asset.name}' if asset.code else asset.name

    def _compute_loan_count(self):
        data = self.env['ski.asset.loan']._read_group(
            [('asset_id', 'in', self.ids)], ['asset_id'], ['__count'])
        counts = {asset.id: count for asset, count in data}
        for asset in self:
            asset.loan_count = counts.get(asset.id, 0)

    # ------------------------------------------------------------------
    # Status aset hanya boleh berubah lewat tombol / alur peminjaman.
    # ------------------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.context.get('ski_asset_state_change'):
            for vals in vals_list:
                if vals.get('state', 'available') != 'available':
                    raise UserError(_('Aset baru harus berstatus Tersedia.'))
        return super().create(vals_list)

    def write(self, vals):
        if 'state' in vals and not self.env.context.get('ski_asset_state_change'):
            raise UserError(_('Status aset tidak dapat diubah manual.'))
        return super().write(vals)

    def _set_state(self, state):
        return self.with_context(ski_asset_state_change=True).write({'state': state})

    def action_set_damaged(self):
        _check_asset_admin(self.env)
        for asset in self:
            if asset.state == 'borrowed' or asset.loan_ids.filtered(
                    lambda loan: loan.state in ACTIVE_LOAN_STATES):
                raise UserError(_('Aset "%s" sedang dipinjam sehingga tidak dapat ditandai Rusak.',
                                  asset.display_name))
            if asset.state != 'available':
                raise UserError(_('Aset "%s" sudah berstatus Rusak.', asset.display_name))
        self._set_state('damaged')

    def action_set_available(self):
        _check_asset_admin(self.env)
        for asset in self:
            if asset.state != 'damaged':
                raise UserError(_('Hanya aset Rusak yang dapat dikembalikan ke status Tersedia.'))
        self._set_state('available')

    def action_view_loans(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Riwayat Peminjaman'),
            'res_model': 'ski.asset.loan',
            'view_mode': 'list,form',
            'domain': [('asset_id', '=', self.id)],
            'context': {'default_asset_id': self.id},
        }


class SkiAssetLoan(models.Model):
    _name = 'ski.asset.loan'
    _description = 'Peminjaman Aset'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_borrow desc, id desc'

    name = fields.Char(string='Nomor', required=True, readonly=True, copy=False,
                       default=lambda self: _('Baru'), index='trigram')
    user_id = fields.Many2one('res.users', string='Peminjam', required=True, index=True,
                              default=lambda self: self.env.user, tracking=True)
    asset_id = fields.Many2one('ski.asset', string='Aset', required=True, index=True,
                               tracking=True, domain="[('state', '=', 'available')]")
    category_id = fields.Many2one(related='asset_id.category_id', string='Kategori')
    date_borrow = fields.Date(string='Tanggal Pinjam', required=True, tracking=True,
                              default=lambda self: _today_wib(self.env))
    date_due = fields.Date(string='Batas Kembali', required=True, tracking=True)
    date_return = fields.Date(string='Tanggal Kembali', readonly=True, copy=False, tracking=True)
    state = fields.Selection(
        [('draft', 'Draft'),
         ('borrowed', 'Dipinjam'),
         ('returned', 'Dikembalikan'),
         ('late', 'Terlambat'),
         ('cancel', 'Dibatalkan')],
        string='Status', default='draft', required=True, readonly=True, copy=False,
        tracking=True, index=True,
    )
    late_days = fields.Integer(string='Hari Terlambat', compute='_compute_fine', store=True)
    company_id = fields.Many2one('res.company', string='Perusahaan', required=True,
                                 default=lambda self: self.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id', string='Mata Uang')
    fine_amount = fields.Monetary(string='Denda', compute='_compute_fine', store=True,
                                  currency_field='currency_id', aggregator='sum')
    notes = fields.Text(string='Keperluan')

    # Penjaga di level database: maksimal satu peminjaman aktif per aset,
    # termasuk saat dua admin mengonfirmasi bersamaan.
    _one_active_loan_per_asset = models.UniqueIndex(
        "(asset_id) WHERE state IN ('borrowed', 'late')",
        'Aset ini sudah memiliki peminjaman aktif (Dipinjam/Terlambat).',
    )

    # ------------------------------------------------------------------
    # Compute & constraints
    # ------------------------------------------------------------------
    @api.depends('state', 'date_due', 'date_return')
    def _compute_fine(self):
        """Denda dihitung dari batas kembali sampai tanggal kembali,
        atau sampai hari ini (WIB) jika aset belum dikembalikan.
        Untuk peminjaman aktif, nilai disegarkan setiap hari oleh cron."""
        today = _today_wib(self.env)
        for loan in self:
            days = 0
            if loan.date_due and loan.state in ('borrowed', 'late', 'returned'):
                end = loan.date_return or today
                days = max((end - loan.date_due).days, 0)
            loan.late_days = days
            loan.fine_amount = days * FINE_PER_DAY

    @api.constrains('date_borrow', 'date_due')
    def _check_dates(self):
        for loan in self:
            if loan.date_due < loan.date_borrow:
                raise ValidationError(_('Batas kembali tidak boleh sebelum tanggal pinjam.'))
            if loan.date_due > loan.date_borrow + timedelta(days=MAX_LOAN_DAYS):
                raise ValidationError(_(
                    'Batas kembali maksimal %(days)s hari dari tanggal pinjam.', days=MAX_LOAN_DAYS))

    @api.onchange('date_borrow')
    def _onchange_date_borrow(self):
        if self.date_borrow and (not self.date_due or self.date_due < self.date_borrow):
            self.date_due = self.date_borrow + timedelta(days=MAX_LOAN_DAYS)

    # ------------------------------------------------------------------
    # CRUD
    # ------------------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        state_change = self.env.context.get('ski_loan_state_change')
        today = _today_wib(self.env)
        sequence = self.env['ir.sequence'].sudo()
        for vals in vals_list:
            if not state_change:
                # Pengajuan selalu dimulai dari Draft.
                vals.pop('state', None)
                vals.pop('date_return', None)
            if not vals.get('name') or vals['name'] == _('Baru'):
                # Tahun pada nomor mengikuti tanggal pembuatan (WIB).
                vals['name'] = sequence.next_by_code('ski.asset.loan', sequence_date=today) or _('Baru')
        return super().create(vals_list)

    def _mail_field_names(self):
        return {
            fname for fname in self._fields
            if fname.startswith(('message_', 'activity_', 'website_message'))
        }

    def write(self, vals):
        if not self.env.context.get('ski_loan_state_change'):
            if 'state' in vals or 'date_return' in vals:
                raise UserError(_('Status dan tanggal kembali hanya berubah melalui tombol aksi.'))
            business_fields = set(vals) - self._mail_field_names()
            locked_on_active = {'asset_id', 'user_id', 'date_borrow', 'company_id'}
            is_admin = self.env.su or self.env.user.has_group(ADMIN_GROUP)
            for loan in self:
                if not is_admin and loan.state != 'draft' and business_fields:
                    raise UserError(_('Peminjaman %s sudah diproses dan hanya dapat diubah '
                                      'oleh Administrator Aset.', loan.name))
                if loan.state in LOCKED_LOAN_STATES and business_fields:
                    raise UserError(_('Peminjaman %s yang sudah Dikembalikan atau Dibatalkan '
                                      'tidak dapat diubah.', loan.name))
                if loan.state in ACTIVE_LOAN_STATES and business_fields & locked_on_active:
                    raise UserError(_('Peminjam, aset, dan tanggal pinjam pada peminjaman %s '
                                      'yang sedang berjalan tidak dapat diubah.', loan.name))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_only_draft(self):
        for loan in self:
            if loan.state != 'draft':
                raise UserError(_('Hanya peminjaman berstatus Draft yang dapat dihapus (%s).', loan.name))

    def _set_state(self, vals):
        return self.with_context(ski_loan_state_change=True).write(vals)

    # ------------------------------------------------------------------
    # Aksi
    # ------------------------------------------------------------------
    def action_confirm(self):
        _check_asset_admin(self.env)
        today = _today_wib(self.env)
        for loan in self:
            if loan.state != 'draft':
                raise UserError(_('Hanya peminjaman Draft yang dapat dikonfirmasi.'))
            asset = loan.asset_id
            if asset.state != 'available':
                raise UserError(_('Aset "%(asset)s" berstatus %(state)s sehingga tidak dapat dipinjam.',
                                  asset=asset.display_name,
                                  state=asset._fields['state'].convert_to_export(asset.state, asset)))
            active = self.search_count([
                ('asset_id', '=', asset.id), ('state', 'in', ACTIVE_LOAN_STATES), ('id', '!=', loan.id),
            ])
            if active:
                raise UserError(_('Aset "%s" sudah memiliki peminjaman aktif.', asset.display_name))
            # Jika konfirmasi dilakukan setelah batas kembali, langsung Terlambat.
            loan._set_state({'state': 'late' if loan.date_due < today else 'borrowed'})
            asset._set_state('borrowed')
        return True

    def action_return(self):
        _check_asset_admin(self.env)
        today = _today_wib(self.env)
        for loan in self:
            if loan.state not in ACTIVE_LOAN_STATES:
                raise UserError(_('Hanya peminjaman Dipinjam atau Terlambat yang dapat dikembalikan.'))
            loan._set_state({'state': 'returned', 'date_return': today})
            loan.asset_id._set_state('available')
        return True

    def action_cancel(self):
        for loan in self:
            if loan.state != 'draft':
                raise UserError(_('Hanya peminjaman Draft yang dapat dibatalkan.'))
        self._set_state({'state': 'cancel'})
        return True

    # ------------------------------------------------------------------
    # Cron
    # ------------------------------------------------------------------
    @api.model
    def _cron_mark_late(self):
        """Dijalankan setiap hari: tandai peminjaman lewat batas sebagai Terlambat
        dan segarkan jumlah hari terlambat & denda peminjaman yang masih aktif."""
        today = _today_wib(self.env)
        overdue = self.search([('state', '=', 'borrowed'), ('date_due', '<', today)])
        overdue._set_state({'state': 'late'})
        active = self.search([('state', 'in', ACTIVE_LOAN_STATES)])
        for fname in ('late_days', 'fine_amount'):
            self.env.add_to_compute(self._fields[fname], active)
        active._recompute_recordset(['late_days', 'fine_amount'])
        return True
