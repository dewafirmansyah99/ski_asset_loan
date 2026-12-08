# from odoo import http


# class SkiAssetLoan(http.Controller):
#     @http.route('/ski_asset_loan/ski_asset_loan', auth='public')
#     def index(self, **kw):
#         return "Hello, world"

#     @http.route('/ski_asset_loan/ski_asset_loan/objects', auth='public')
#     def list(self, **kw):
#         return http.request.render('ski_asset_loan.listing', {
#             'root': '/ski_asset_loan/ski_asset_loan',
#             'objects': http.request.env['ski_asset_loan.ski_asset_loan'].search([]),
#         })

#     @http.route('/ski_asset_loan/ski_asset_loan/objects/<model("ski_asset_loan.ski_asset_loan"):obj>', auth='public')
#     def object(self, obj, **kw):
#         return http.request.render('ski_asset_loan.object', {
#             'object': obj
#         })

