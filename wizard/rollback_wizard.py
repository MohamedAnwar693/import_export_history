from odoo import api, fields, models, _
from odoo.exceptions import UserError


class ImportRollbackWizard(models.TransientModel):
    _name = 'import.rollback.wizard'
    _description = 'Import Rollback Wizard'

    history_id = fields.Many2one(
        'import.export.history',
        string='Import to Rollback',
        required=True,
        ondelete='cascade',
    )
    history_name = fields.Char(related='history_id.name', string='Reference')
    model_display_name = fields.Char(
        related='history_id.model_display_name',
        string='Model',
    )
    created_count = fields.Integer(related='history_id.created_count')
    updated_count = fields.Integer(related='history_id.updated_count')
    line_count = fields.Integer(related='history_id.line_count')
    import_date = fields.Datetime(related='history_id.create_date', string='Import Date')

    reason = fields.Text(
        string='Rollback Reason',
        help='Optional note explaining why this import is being rolled back',
    )
    confirmed = fields.Boolean(
        string='I confirm I want to rollback this import',
        required=True,
    )

    records_to_delete = fields.Integer(
        string='Records to Delete',
        compute='_compute_rollback_preview',
    )
    records_to_restore = fields.Integer(
        string='Records to Restore',
        compute='_compute_rollback_preview',
    )
    warning_message = fields.Text(
        string='Warning',
        compute='_compute_rollback_preview',
    )

    @api.depends('history_id')
    def _compute_rollback_preview(self):
        for rec in self:
            if not rec.history_id:
                rec.records_to_delete = 0
                rec.records_to_restore = 0
                rec.warning_message = ''
                continue
            lines = rec.history_id.history_line_ids
            rec.records_to_delete = len(lines.filtered(lambda l: l.operation == 'create'))
            rec.records_to_restore = len(lines.filtered(lambda l: l.operation == 'update'))
            warnings = []
            if rec.records_to_delete > 0:
                warnings.append(
                    f"⚠️  {rec.records_to_delete} record(s) will be permanently deleted."
                )
            if rec.records_to_restore > 0:
                warnings.append(
                    f"↩️  {rec.records_to_restore} record(s) will be restored to their previous values."
                )
            warnings.append(
                "This action cannot be undone. The rollback itself is recorded in history."
            )
            rec.warning_message = '\n'.join(warnings)

    def action_confirm_rollback(self):
        self.ensure_one()
        if not self.confirmed:
            raise UserError(_('Please confirm that you want to rollback this import.'))
        result = self.history_id.action_do_rollback(reason=self.reason or '')
        return result
