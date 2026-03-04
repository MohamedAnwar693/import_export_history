import json
from odoo import api, fields, models, _
from odoo.exceptions import UserError


class ImportProfile(models.Model):
    _name = 'import.export.profile'
    _description = 'Saved Import Profile'
    _order = 'name'

    name = fields.Char(string='Profile Name', required=True)
    model_id = fields.Many2one(
        'ir.model',
        string='Model',
        required=True,
        ondelete='cascade',
    )
    model_name = fields.Char(related='model_id.model', store=True)
    model_display_name = fields.Char(related='model_id.name', store=True)

    description = fields.Text(string='Description')
    is_active = fields.Boolean(string='Active', default=True)

    column_mapping = fields.Text(
        string='Column Mapping (JSON)',
        required=True,
        help='JSON array defining how CSV columns map to Odoo fields',
    )

    encoding = fields.Char(string='Default Encoding', default='utf-8')
    separator = fields.Char(string='Default Separator', default=',')
    has_header = fields.Boolean(string='File Has Header Row', default=True)
    skip_errors = fields.Boolean(
        string='Skip Rows with Errors',
        default=False,
        help='If checked, rows that fail validation are skipped instead of aborting the import',
    )

    source_history_id = fields.Many2one(
        'import.export.history',
        string='Created From',
        ondelete='set null',
    )
    use_count = fields.Integer(
        string='Times Used',
        compute='_compute_use_count',
    )
    last_used = fields.Datetime(
        string='Last Used',
        compute='_compute_use_count',
    )
    user_id = fields.Many2one(
        'res.users',
        string='Created By',
        default=lambda self: self.env.user,
    )

    mapping_preview = fields.Html(
        string='Mapping Preview',
        compute='_compute_mapping_preview',
        sanitize=False,
    )

    @api.depends('model_id')
    def _compute_use_count(self):
        for rec in self:
            histories = self.env['import.export.history'].search([
                ('profile_id', '=', rec.id)
            ])
            rec.use_count = len(histories)
            rec.last_used = max(histories.mapped('create_date'), default=False)

    @api.depends('column_mapping')
    def _compute_mapping_preview(self):
        for rec in self:
            if not rec.column_mapping:
                rec.mapping_preview = '<em>No mapping defined</em>'
                continue
            try:
                mapping = json.loads(rec.column_mapping)
                rows = ''.join(
                    f'<tr><td><code>{m.get("csv_column", "")}</code></td>'
                    f'<td>→</td>'
                    f'<td><strong>{m.get("odoo_field", "")}</strong></td>'
                    f'<td>{m.get("label", "")}</td></tr>'
                    for m in mapping
                )
                rec.mapping_preview = f'''
                    <table class="o_list_table table table-sm">
                        <thead><tr>
                            <th>CSV Column</th><th></th>
                            <th>Odoo Field</th><th>Label</th>
                        </tr></thead>
                        <tbody>{rows}</tbody>
                    </table>'''
            except Exception:
                rec.mapping_preview = f'<pre>{rec.column_mapping}</pre>'

    def action_view_history(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Imports Using Profile: %s') % self.name,
            'res_model': 'import.export.history',
            'view_mode': 'list,form',
            'domain': [('profile_id', '=', self.id)],
        }

    def get_mapping_dict(self):
        self.ensure_one()
        if not self.column_mapping:
            return []
        try:
            return json.loads(self.column_mapping)
        except Exception:
            return []
