import json
from odoo import api, fields, models, _


class ImportHistoryLine(models.Model):
    _name = 'import.export.history.line'
    _description = 'Import History Line (Per Record)'
    _order = 'id desc'

    history_id = fields.Many2one(
        'import.export.history',
        string='Import History',
        required=True,
        ondelete='cascade',
        index=True,
    )
    model_name = fields.Char(
        related='history_id.model_name',
        string='Model',
        store=True,
    )
    record_id = fields.Integer(
        string='Record ID',
        index=True,
        help='Database ID of the created or updated record',
    )
    record_name = fields.Char(
        string='Record Name',
        help='Display name of the record at import time',
    )
    operation = fields.Selection([
        ('create', 'Created'),
        ('update', 'Updated'),
        ('skip', 'Skipped'),
        ('error', 'Error'),
    ], string='Operation', required=True, index=True)

    state = fields.Selection([
        ('done', 'Applied'),
        ('rolled_back', 'Rolled Back'),
    ], string='Status', default='done')

    values_before = fields.Text(
        string='Values Before',
        help='JSON snapshot of the record before import (for updates)',
    )
    values_after = fields.Text(
        string='Values After',
        help='JSON snapshot of the record after import',
    )
    changed_fields = fields.Text(
        string='Changed Fields',
        help='JSON list of field names that changed',
    )
    error_message = fields.Text(string='Error Message')
    row_number = fields.Integer(string='CSV Row #')

    changed_fields_display = fields.Char(
        string='Changed Fields',
        compute='_compute_changed_fields_display',
    )
    diff_display = fields.Html(
        string='Changes',
        compute='_compute_diff_display',
        sanitize=False,
    )

    @api.depends('changed_fields')
    def _compute_changed_fields_display(self):
        for rec in self:
            if rec.changed_fields:
                try:
                    fields_list = json.loads(rec.changed_fields)
                    rec.changed_fields_display = ', '.join(fields_list)
                except Exception:
                    rec.changed_fields_display = rec.changed_fields
            else:
                rec.changed_fields_display = ''

    @api.depends('values_before', 'values_after', 'operation')
    def _compute_diff_display(self):
        for rec in self:
            if rec.operation == 'create' and rec.values_after:
                try:
                    after = json.loads(rec.values_after)
                    rows = ''.join(
                        f'<tr><td class="ieh-field">{k}</td>'
                        f'<td class="ieh-new">{v}</td></tr>'
                        for k, v in list(after.items())[:20]
                    )
                    rec.diff_display = f'''
                        <table class="ieh-diff-table">
                            <thead><tr>
                                <th>Field</th><th>Value</th>
                            </tr></thead>
                            <tbody>{rows}</tbody>
                        </table>'''
                except Exception:
                    rec.diff_display = '<em>No preview available</em>'

            elif rec.operation == 'update' and rec.values_before and rec.values_after:
                try:
                    before = json.loads(rec.values_before)
                    after = json.loads(rec.values_after)
                    rows = ''
                    for key in after:
                        old_val = before.get(key, '')
                        new_val = after.get(key, '')
                        if str(old_val) != str(new_val):
                            rows += (
                                f'<tr>'
                                f'<td class="ieh-field">{key}</td>'
                                f'<td class="ieh-old">{old_val}</td>'
                                f'<td class="ieh-new">{new_val}</td>'
                                f'</tr>'
                            )
                    rec.diff_display = f'''
                        <table class="ieh-diff-table">
                            <thead><tr>
                                <th>Field</th><th>Before</th><th>After</th>
                            </tr></thead>
                            <tbody>{rows or "<tr><td colspan=3>No changes detected</td></tr>"}</tbody>
                        </table>'''
                except Exception:
                    rec.diff_display = '<em>No diff available</em>'
            else:
                rec.diff_display = f'<em>{rec.error_message or "No details"}</em>'

    def action_open_record(self):
        self.ensure_one()
        if not self.record_id or not self.model_name:
            return
        return {
            'type': 'ir.actions.act_window',
            'res_model': self.model_name,
            'res_id': self.record_id,
            'view_mode': 'form',
            'target': 'current',
        }
