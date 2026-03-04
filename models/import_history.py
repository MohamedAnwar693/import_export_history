import json
import logging
from datetime import datetime

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError

_logger = logging.getLogger(__name__)


class ImportHistory(models.Model):
    _name = 'import.export.history'
    _description = 'Import History'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'create_date desc'
    _rec_name = 'name'

    name = fields.Char(
        string='Reference',
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _('New'),
    )
    model_id = fields.Many2one(
        'ir.model',
        string='Model',
        required=True,
        ondelete='cascade',
        index=True,
    )
    model_name = fields.Char(
        related='model_id.model',
        string='Model Technical Name',
        store=True,
    )
    model_display_name = fields.Char(
        related='model_id.name',
        string='Object',
        store=True,
    )
    state = fields.Selection([
        ('preview', 'Preview'),
        ('done', 'Completed'),
        ('rolled_back', 'Rolled Back'),
        ('failed', 'Failed'),
    ], string='Status', default='preview', tracking=True, index=True)

    import_type = fields.Selection([
        ('create', 'Create Records'),
        ('update', 'Update Records'),
        ('mixed', 'Create & Update'),
    ], string='Import Type', compute='_compute_import_type', store=True)

    file_name = fields.Char(string='File Name')
    file_data = fields.Binary(string='Original File', attachment=True)
    file_size = fields.Integer(string='File Size (bytes)')
    encoding = fields.Char(string='Encoding', default='utf-8')
    separator = fields.Char(string='Separator', default=',')

    profile_id = fields.Many2one(
        'import.export.profile',
        string='Import Profile',
        ondelete='set null',
    )

    # Statistics
    total_rows = fields.Integer(string='Total Rows', default=0)
    created_count = fields.Integer(string='Records Created', default=0)
    updated_count = fields.Integer(string='Records Updated', default=0)
    failed_count = fields.Integer(string='Records Failed', default=0)
    skipped_count = fields.Integer(string='Records Skipped', default=0)

    # Rollback info
    can_rollback = fields.Boolean(
        string='Can Rollback',
        compute='_compute_can_rollback',
        store=True,
    )
    rollback_date = fields.Datetime(string='Rolled Back On')
    rollback_user_id = fields.Many2one('res.users', string='Rolled Back By')
    rollback_note = fields.Text(string='Rollback Reason')

    # Related records
    history_line_ids = fields.One2many(
        'import.export.history.line',
        'history_id',
        string='Import Lines',
    )
    line_count = fields.Integer(
        string='Line Count',
        compute='_compute_line_count',
    )

    # Column mapping stored as JSON
    column_mapping = fields.Text(
        string='Column Mapping (JSON)',
        help='JSON representation of field-to-column mapping used in this import',
    )

    # Duration
    start_time = fields.Datetime(string='Start Time')
    end_time = fields.Datetime(string='End Time')
    duration = fields.Float(
        string='Duration (seconds)',
        compute='_compute_duration',
        store=True,
    )

    user_id = fields.Many2one(
        'res.users',
        string='Imported By',
        default=lambda self: self.env.user,
        index=True,
    )
    notes = fields.Text(string='Notes')
    error_log = fields.Text(string='Error Log')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code(
                    'import.export.history'
                ) or _('New')
        return super().create(vals_list)

    @api.depends('created_count', 'updated_count')
    def _compute_import_type(self):
        for rec in self:
            if rec.created_count > 0 and rec.updated_count > 0:
                rec.import_type = 'mixed'
            elif rec.updated_count > 0:
                rec.import_type = 'update'
            else:
                rec.import_type = 'create'

    @api.depends('state', 'history_line_ids')
    def _compute_can_rollback(self):
        for rec in self:
            rec.can_rollback = (
                rec.state == 'done'
                and bool(rec.history_line_ids)
            )

    @api.depends('history_line_ids')
    def _compute_line_count(self):
        for rec in self:
            rec.line_count = len(rec.history_line_ids)

    @api.depends('start_time', 'end_time')
    def _compute_duration(self):
        for rec in self:
            if rec.start_time and rec.end_time:
                delta = rec.end_time - rec.start_time
                rec.duration = delta.total_seconds()
            else:
                rec.duration = 0.0

    def action_rollback(self):
        self.ensure_one()
        if not self.can_rollback:
            raise UserError(_(
                'This import cannot be rolled back. It may have already been '
                'rolled back or contains no reversible changes.'
            ))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Rollback Import'),
            'res_model': 'import.rollback.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_history_id': self.id},
        }

    def action_do_rollback(self, reason=''):
        self.ensure_one()
        if not self.can_rollback:
            raise UserError(_('This import cannot be rolled back.'))

        Model = self.env[self.model_name]
        errors = []
        rolled_back = 0
        deleted = 0

        for line in self.history_line_ids.sorted('id', reverse=True):
            try:
                if line.operation == 'create':
                    # Delete the created record
                    record = Model.browse(line.record_id)
                    if record.exists():
                        record.unlink()
                        deleted += 1
                elif line.operation == 'update':
                    # Restore the original values
                    record = Model.browse(line.record_id)
                    if record.exists() and line.values_before:
                        before = json.loads(line.values_before)
                        record.write(before)
                        rolled_back += 1
                line.state = 'rolled_back'
            except Exception as e:
                errors.append(f"Record {line.record_id}: {str(e)}")
                _logger.error(
                    "Rollback error for history %s, line %s: %s",
                    self.id, line.id, str(e)
                )

        self.write({
            'state': 'rolled_back',
            'rollback_date': fields.Datetime.now(),
            'rollback_user_id': self.env.user.id,
            'rollback_note': reason,
        })
        self.message_post(
            body=_(
                'Import rolled back by %(user)s. '
                '%(deleted)s records deleted, %(updated)s records restored.',
                user=self.env.user.name,
                deleted=deleted,
                updated=rolled_back,
            )
        )
        if errors:
            self.error_log = (self.error_log or '') + '\n\nRollback Errors:\n' + '\n'.join(errors)

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Rollback Complete'),
                'message': _(
                    '%(deleted)s records deleted, %(updated)s records restored.',
                    deleted=deleted,
                    updated=rolled_back,
                ),
                'type': 'success',
                'sticky': False,
            }
        }

    def action_view_lines(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Import Details - %s') % self.name,
            'res_model': 'import.export.history.line',
            'view_mode': 'list,form',
            'domain': [('history_id', '=', self.id)],
            'context': {'default_history_id': self.id},
        }

    def action_save_as_profile(self):
        self.ensure_one()
        if not self.column_mapping:
            raise UserError(_('No column mapping found in this import to save as a profile.'))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Save as Import Profile'),
            'res_model': 'import.export.profile',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_model_id': self.model_id.id,
                'default_column_mapping': self.column_mapping,
                'default_source_history_id': self.id,
            },
        }
