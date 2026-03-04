from odoo import api, fields, models, _


class ExportHistory(models.Model):
    _name = 'import.export.export_history'
    _description = 'Export History'
    _order = 'create_date desc'

    name = fields.Char(
        string='Reference',
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _('New'),
    )
    model_id = fields.Many2one('ir.model', string='Model', required=True)
    model_display_name = fields.Char(related='model_id.name', store=True)
    model_name = fields.Char(related='model_id.model', store=True)

    file_name = fields.Char(string='File Name')
    file_data = fields.Binary(string='Exported File', attachment=True)
    file_format = fields.Selection([
        ('csv', 'CSV'),
        ('xlsx', 'Excel'),
        ('json', 'JSON'),
    ], string='Format', default='csv')

    record_count = fields.Integer(string='Records Exported')
    field_list = fields.Text(string='Exported Fields (JSON)')
    domain = fields.Text(string='Filter Domain')

    user_id = fields.Many2one(
        'res.users',
        string='Exported By',
        default=lambda self: self.env.user,
    )
    notes = fields.Text(string='Notes')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code(
                    'import.export.export_history'
                ) or _('New')
        return super().create(vals_list)

    def action_redownload(self):
        self.ensure_one()
        if not self.file_data:
            return
        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/import.export.export_history/{self.id}/file_data/{self.file_name}?download=true',
            'target': 'self',
        }
