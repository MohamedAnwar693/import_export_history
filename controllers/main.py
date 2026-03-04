import json
import logging

from odoo import http, _
from odoo.http import request

_logger = logging.getLogger(__name__)


class ImportExportHistoryController(http.Controller):

    @http.route(
        '/import_export_history/get_profiles',
        type='json',
        auth='user',
    )
    def get_profiles(self, model_name=None):
        domain = [('is_active', '=', True)]
        if model_name:
            model = request.env['ir.model'].sudo().search(
                [('model', '=', model_name)], limit=1
            )
            if model:
                domain.append(('model_id', '=', model.id))

        profiles = request.env['import.export.profile'].search_read(
            domain,
            fields=['id', 'name', 'model_display_name', 'column_mapping',
                    'encoding', 'separator', 'has_header', 'use_count'],
            order='name',
        )
        return {'profiles': profiles}

    @http.route(
        '/import_export_history/recent',
        type='json',
        auth='user',
    )
    def get_recent_history(self, model_name=None, limit=10):
        domain = [('state', 'in', ['done', 'rolled_back'])]
        if model_name:
            domain.append(('model_name', '=', model_name))

        histories = request.env['import.export.history'].search_read(
            domain,
            fields=['id', 'name', 'model_display_name', 'state', 'create_date',
                    'created_count', 'updated_count', 'failed_count', 'can_rollback'],
            limit=limit,
            order='create_date desc',
        )
        return {'histories': histories}

    @http.route(
        '/import_export_history/rollback/<int:history_id>',
        type='json',
        auth='user',
        methods=['POST'],
    )
    def rollback_history(self, history_id, reason=''):
        history = request.env['import.export.history'].browse(history_id)
        if not history.exists():
            return {'error': 'History record not found'}
        if not history.can_rollback:
            return {'error': 'This import cannot be rolled back'}
        try:
            history.action_do_rollback(reason=reason)
            return {'success': True, 'message': 'Rollback completed'}
        except Exception as e:
            return {'error': str(e)}
