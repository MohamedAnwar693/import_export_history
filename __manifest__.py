{
    'name': 'Import/Export History & Rollback',
    'version': '19.0.1.0.0',
    'category': 'Tools',
    'summary': 'Log import/export operations with rollback, preview, and saved profiles',
    'description': """
        Import/Export History & Rollback
        =================================
        This module solves the anxiety around "permanent imports" by providing:
        
        * **Full Import History**: Every import is logged with before/after snapshots
        * **One-Click Rollback**: Undo any import operation completely
        * **Preview Before Commit**: See exactly what will change before confirming
        * **Saved Import Profiles**: Save column mappings for repeated use
        * **Export History**: Track all data exports with downloadable copies
        * **Diff View**: Visual comparison of before/after changes per record
    """,
    'author': 'Mohamed Anwar',
    'depends': ['base', 'web', 'mail'],
    'data': [
        'security/ir.model.access.csv',
        'security/security.xml',
        'data/sequence_data.xml',
        'views/import_history_views.xml',
        'views/export_history_views.xml',
        'views/import_profile_views.xml',
        'views/menu_views.xml',
        'wizard/import_preview_wizard_views.xml',
        'wizard/rollback_wizard_views.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'import_export_history/static/src/css/import_history.css',
            'import_export_history/static/src/js/import_interceptor.js',
            'import_export_history/static/src/xml/import_history_templates.xml',
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
}
