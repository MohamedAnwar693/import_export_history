import base64
import csv
import io
import json
import logging
from datetime import datetime

from odoo import api, fields, models, _
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class ImportPreviewWizard(models.TransientModel):
    _name = 'import.preview.wizard'
    _description = 'Import Preview Wizard'

    model_id = fields.Many2one('ir.model', string='Import Into', required=True)
    model_name = fields.Char(related='model_id.model')
    file_data = fields.Binary(string='CSV File', required=True)
    file_name = fields.Char(string='File Name')
    encoding = fields.Char(string='Encoding', default='utf-8')
    separator = fields.Char(string='Separator', default=',')
    has_header = fields.Boolean(string='File Has Header Row', default=True)
    profile_id = fields.Many2one(
        'import.export.profile',
        string='Use Saved Profile',
        domain="[('model_id', '=', model_id)]",
    )
    save_profile = fields.Boolean(string='Save as New Profile After Import')
    new_profile_name = fields.Char(string='New Profile Name')

    column_mapping = fields.Text(string='Column Mapping (JSON)')

    preview_html = fields.Html(
        string='Preview',
        compute='_compute_preview',
        sanitize=False,
    )
    preview_rows = fields.Integer(string='Rows in File', default=0)
    has_errors = fields.Boolean(string='Has Validation Errors', default=False)
    preview_error = fields.Text(string='Preview Error')

    state = fields.Selection([
        ('setup', 'Setup'),
        ('preview', 'Preview'),
        ('importing', 'Importing'),
    ], default='setup')

    @api.onchange('profile_id')
    def _onchange_profile(self):
        if self.profile_id:
            self.column_mapping = self.profile_id.column_mapping
            self.encoding = self.profile_id.encoding or self.encoding
            self.separator = self.profile_id.separator or self.separator
            self.has_header = self.profile_id.has_header

    @api.depends('file_data', 'separator', 'encoding', 'has_header', 'column_mapping')
    def _compute_preview(self):
        for rec in self:
            if not rec.file_data:
                rec.preview_html = '<p class="text-muted">Upload a file to see a preview.</p>'
                continue
            try:
                raw = base64.b64decode(rec.file_data)
                text = raw.decode(rec.encoding or 'utf-8', errors='replace')
                sep = rec.separator or ','
                reader = csv.reader(io.StringIO(text), delimiter=sep)
                rows = list(reader)
                if not rows:
                    rec.preview_html = '<p>File is empty.</p>'
                    continue

                header = rows[0] if rec.has_header else [f'Col {i+1}' for i in range(len(rows[0]))]
                data_rows = rows[1:11] if rec.has_header else rows[:10]
                rec.preview_rows = len(rows) - (1 if rec.has_header else 0)

                th = ''.join(f'<th>{h}</th>' for h in header)
                tbody = ''
                for i, row in enumerate(data_rows):
                    cells = ''.join(f'<td>{v}</td>' for v in row)
                    tbody += f'<tr>{cells}</tr>'

                rec.preview_html = f'''
                    <div class="ieh-preview-info mb-2">
                        <span class="badge bg-info">{rec.preview_rows} rows detected</span>
                        <span class="text-muted ms-2">Showing first {len(data_rows)} rows</span>
                    </div>
                    <div class="table-responsive">
                        <table class="table table-sm table-bordered ieh-preview-table">
                            <thead class="table-light"><tr>{th}</tr></thead>
                            <tbody>{tbody}</tbody>
                        </table>
                    </div>'''
            except Exception as e:
                rec.preview_html = f'<div class="alert alert-danger">Error reading file: {str(e)}</div>'

    def action_generate_preview(self):
        self.state = 'preview'
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
        }

    def action_confirm_import(self):
        self.ensure_one()
        if not self.file_data:
            raise UserError(_('No file to import.'))

        history = self.env['import.export.history'].create({
            'model_id': self.model_id.id,
            'file_name': self.file_name,
            'file_data': self.file_data,
            'encoding': self.encoding,
            'separator': self.separator,
            'profile_id': self.profile_id.id if self.profile_id else False,
            'column_mapping': self.column_mapping,
            'state': 'preview',
            'start_time': fields.Datetime.now(),
        })

        try:
            self._do_import(history)
            history.write({
                'state': 'done',
                'end_time': fields.Datetime.now(),
            })

            if self.save_profile and self.new_profile_name:
                self.env['import.export.profile'].create({
                    'name': self.new_profile_name,
                    'model_id': self.model_id.id,
                    'column_mapping': self.column_mapping or '[]',
                    'encoding': self.encoding,
                    'separator': self.separator,
                    'has_header': self.has_header,
                    'source_history_id': history.id,
                })

        except Exception as e:
            history.write({
                'state': 'failed',
                'end_time': fields.Datetime.now(),
                'error_log': str(e),
            })
            raise

        return {
            'type': 'ir.actions.act_window',
            'name': _('Import Complete'),
            'res_model': 'import.export.history',
            'res_id': history.id,
            'view_mode': 'form',
            'target': 'current',
        }

    def _do_import(self, history):
        raw = base64.b64decode(self.file_data)
        text = raw.decode(self.encoding or 'utf-8', errors='replace')
        sep = self.separator or ','
        reader = csv.DictReader(io.StringIO(text), delimiter=sep)

        Model = self.env[self.model_name]
        mapping = json.loads(self.column_mapping or '[]')
        field_map = {m['csv_column']: m['odoo_field'] for m in mapping}

        created = updated = failed = skipped = 0
        lines_to_create = []

        for row_num, row in enumerate(reader, start=2):
            try:
                vals = {}
                for csv_col, odoo_field in field_map.items():
                    if csv_col in row:
                        vals[odoo_field] = row[csv_col] or False

                if not vals:
                    skipped += 1
                    continue

                record_id_val = vals.pop('id', None)
                if record_id_val:
                    try:
                        existing = Model.browse(int(record_id_val))
                        if existing.exists():
                            before_vals = {
                                f: existing[f]
                                for f in vals
                                if f in existing._fields
                            }
                            before_json = self._serialize_vals(before_vals)
                            existing.write(vals)
                            after_json = self._serialize_vals(vals)

                            lines_to_create.append({
                                'history_id': history.id,
                                'record_id': existing.id,
                                'record_name': existing.display_name if hasattr(existing, 'display_name') else str(existing.id),
                                'operation': 'update',
                                'values_before': json.dumps(before_json),
                                'values_after': json.dumps(after_json),
                                'changed_fields': json.dumps(list(vals.keys())),
                                'row_number': row_num,
                            })
                            updated += 1
                            continue
                    except (ValueError, TypeError):
                        pass

                new_record = Model.create(vals)
                after_json = self._serialize_vals(vals)
                lines_to_create.append({
                    'history_id': history.id,
                    'record_id': new_record.id,
                    'record_name': new_record.display_name if hasattr(new_record, 'display_name') else str(new_record.id),
                    'operation': 'create',
                    'values_before': json.dumps({}),
                    'values_after': json.dumps(after_json),
                    'changed_fields': json.dumps(list(vals.keys())),
                    'row_number': row_num,
                })
                created += 1

            except Exception as e:
                lines_to_create.append({
                    'history_id': history.id,
                    'record_id': 0,
                    'operation': 'error',
                    'error_message': str(e),
                    'row_number': row_num,
                })
                failed += 1

        if lines_to_create:
            self.env['import.export.history.line'].create(lines_to_create)

        history.write({
            'total_rows': created + updated + failed + skipped,
            'created_count': created,
            'updated_count': updated,
            'failed_count': failed,
            'skipped_count': skipped,
        })

    def _serialize_vals(self, vals):
        result = {}
        for k, v in vals.items():
            if hasattr(v, 'id'):
                result[k] = v.id
            elif isinstance(v, (list, tuple)):
                result[k] = list(v)
            else:
                result[k] = v
        return result
