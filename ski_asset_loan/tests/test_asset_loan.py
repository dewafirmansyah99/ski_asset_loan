from datetime import date

from freezegun import freeze_time

from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tools import mute_logger


@tagged('post_install', '-at_install')
class TestAssetLoan(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        group_user = cls.env.ref('ski_asset_loan.group_ski_asset_user')
        group_admin = cls.env.ref('ski_asset_loan.group_ski_asset_admin')
        Users = cls.env['res.users'].with_context(no_reset_password=True)
        cls.employee = Users.create({
            'name': 'Karyawan', 'login': 'ski_employee',
            'group_ids': [Command.set([group_user.id])],
        })
        cls.employee2 = Users.create({
            'name': 'Karyawan 2', 'login': 'ski_employee2',
            'group_ids': [Command.set([group_user.id])],
        })
        cls.admin = Users.create({
            'name': 'Admin Aset', 'login': 'ski_admin',
            'group_ids': [Command.set([group_admin.id])],
        })
        cls.category = cls.env['ski.asset.category'].create({'name': 'Laptop'})
        cls.asset = cls.env['ski.asset'].create({
            'name': 'ThinkPad E14', 'code': 'T-0001', 'category_id': cls.category.id,
        })

    def _loan(self, user=None, **vals):
        user = user or self.employee
        values = {'asset_id': self.asset.id, 'date_borrow': date(2026, 3, 5), 'date_due': date(2026, 3, 10)}
        values.update(vals)
        return self.env['ski.asset.loan'].with_user(user).create(values)

    @freeze_time('2026-03-05 10:00:00')
    def test_sequence_and_defaults(self):
        loan = self._loan()
        self.assertRegex(loan.name, r'^PINJ/2026/\d{4}$')
        self.assertEqual(loan.user_id, self.employee)
        self.assertEqual(loan.state, 'draft')

    @freeze_time('2026-03-04 18:00:00')  # 01:00 WIB tanggal 5 Maret
    def test_today_follows_wib(self):
        loan = self.env['ski.asset.loan'].with_user(self.employee).create({
            'asset_id': self.asset.id, 'date_due': date(2026, 3, 6)})
        self.assertEqual(loan.date_borrow, date(2026, 3, 5))

    def test_unique_code(self):
        with self.assertRaises(Exception), mute_logger('odoo.sql_db'), self.cr.savepoint():
            self.env['ski.asset'].create({'name': 'Dup', 'code': 'T-0001'})
            self.env.flush_all()

    def test_date_rules(self):
        with self.assertRaises(ValidationError):
            self._loan(date_due=date(2026, 3, 4))
        with self.assertRaises(ValidationError):
            self._loan(date_due=date(2026, 3, 13))
        self._loan(date_due=date(2026, 3, 12))  # tepat 7 hari: boleh

    @freeze_time('2026-03-05 10:00:00')
    def test_flow_confirm_return_with_fine(self):
        loan = self._loan()
        with self.assertRaises(AccessError):
            loan.with_user(self.employee).action_confirm()
        loan.with_user(self.admin).action_confirm()
        self.assertEqual(loan.state, 'borrowed')
        self.assertEqual(self.asset.state, 'borrowed')

        with freeze_time('2026-03-11 10:00:00'):
            self.env['ski.asset.loan']._cron_mark_late()
            self.assertEqual(loan.state, 'late')
            self.assertEqual(loan.late_days, 1)
            self.assertEqual(loan.fine_amount, 10000)

        with freeze_time('2026-03-13 10:00:00'):
            with self.assertRaises(AccessError):
                loan.with_user(self.employee).action_return()
            loan.with_user(self.admin).action_return()
            self.assertEqual(loan.state, 'returned')
            self.assertEqual(loan.date_return, date(2026, 3, 13))
            self.assertEqual(loan.late_days, 3)
            self.assertEqual(loan.fine_amount, 30000)
            self.assertEqual(self.asset.state, 'available')

        # final: tidak bisa diubah / dihapus
        with self.assertRaises(UserError):
            loan.with_user(self.admin).write({'notes': 'ubah'})
        with self.assertRaises(UserError):
            loan.with_user(self.admin).unlink()

    @freeze_time('2026-03-05 10:00:00')
    def test_only_admin_edits_active_loan(self):
        loan = self._loan(date_due=date(2026, 3, 8))
        loan.with_user(self.employee).write({'notes': 'draft boleh diubah'})
        loan.with_user(self.admin).action_confirm()
        with self.assertRaises(UserError):
            loan.with_user(self.employee).write({'date_due': date(2026, 3, 12)})
        loan.with_user(self.admin).write({'date_due': date(2026, 3, 12)})
        self.assertEqual(loan.date_due, date(2026, 3, 12))
        with self.assertRaises(UserError):
            loan.with_user(self.admin).write({'asset_id': self.asset.copy({'code': 'T-0002'}).id})

    @freeze_time('2026-03-05 10:00:00')
    def test_single_active_loan(self):
        loan1 = self._loan()
        loan2 = self._loan(user=self.employee2)
        loan1.with_user(self.admin).action_confirm()
        with self.assertRaises(UserError):
            loan2.with_user(self.admin).action_confirm()

    def test_cancel_only_draft(self):
        loan = self._loan()
        loan.action_cancel()
        self.assertEqual(loan.state, 'cancel')
        with self.assertRaises(UserError):
            loan.action_cancel()
        with self.assertRaises(UserError):
            loan.write({'notes': 'x'})
        with self.assertRaises(UserError):
            loan.unlink()

    def test_asset_state_not_manual(self):
        with self.assertRaises(UserError):
            self.asset.write({'state': 'damaged'})
        with self.assertRaises(UserError):
            self._loan().write({'state': 'borrowed'})

    @freeze_time('2026-03-05 10:00:00')
    def test_damaged_rules(self):
        loan = self._loan()
        loan.with_user(self.admin).action_confirm()
        with self.assertRaises(UserError):
            self.asset.with_user(self.admin).action_set_damaged()
        loan.with_user(self.admin).action_return()
        with self.assertRaises(AccessError):
            self.asset.with_user(self.employee).action_set_damaged()
        self.asset.with_user(self.admin).action_set_damaged()
        self.assertEqual(self.asset.state, 'damaged')
        with self.assertRaises(UserError):
            self._loan().with_user(self.admin).action_confirm()
        self.asset.with_user(self.admin).action_set_available()
        self.assertEqual(self.asset.state, 'available')

    def test_access_rights(self):
        own = self._loan()
        other = self._loan(user=self.employee2)
        Loan = self.env['ski.asset.loan']
        self.assertEqual(Loan.with_user(self.employee).search([('id', 'in', (own | other).ids)]), own)
        self.assertEqual(Loan.with_user(self.admin).search([('id', 'in', (own | other).ids)]), own | other)
        with self.assertRaises(AccessError):
            self._loan(user_id=self.employee2.id)
        with self.assertRaises(AccessError):
            self.asset.with_user(self.employee).write({'name': 'x'})
        with self.assertRaises(AccessError):
            self.category.with_user(self.employee).write({'name': 'x'})
        self.assertTrue(self.asset.with_user(self.employee).name)

    @freeze_time('2026-03-05 10:00:00')
    def test_fine_grouped_by_user(self):
        loan = self._loan()
        loan.with_user(self.admin).action_confirm()
        with freeze_time('2026-03-12 10:00:00'):
            self.env['ski.asset.loan']._cron_mark_late()
        groups = self.env['ski.asset.loan']._read_group(
            [('id', '=', loan.id)], ['user_id'], ['fine_amount:sum'])
        self.assertEqual(groups, [(self.employee, 20000)])
