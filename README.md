# Import/Export History & Rollback — Odoo v19 Module

**Module technical name:** `import_export_history`

Solves the #1 user anxiety with Odoo imports: *"what if I mess up my data?"*

---

## Features

### ✅ Full Import History
Every import is automatically logged with:
- Who imported, when, and from which file
- How many records were created / updated / failed
- Duration and status

### ↩ One-Click Rollback
- **Created records** during an import? They'll be **deleted**.
- **Updated records**? They'll be **restored to their pre-import values**.
- Rollback is confirmed via a wizard showing exactly what will happen.
- Rollbacks are themselves logged (who, when, why).

### 👁 Preview Before Committing
- Upload your CSV and see the first 10 rows before committing.
- Validate column mappings before any data is written.

### 💾 Saved Import Profiles
- Save your column mappings as reusable profiles.
- Profiles are scoped per model (e.g. "Monthly Contact Import").
- Select a profile when importing to auto-fill all settings.
- View how many times each profile has been used.

### 📤 Export History
- Every CSV/Excel export is logged.
- Re-download any past export at any time.

---

## Installation

1. Copy `import_export_history/` into your Odoo addons path.
2. Restart the Odoo server.
3. Go to **Apps** → Search `Import Export History` → Install.

---

## Usage

### Importing Data (with History)

1. Navigate to **Import/Export** → **Import History**
2. Click **New Import** (or use the wizard from any model's Action menu)
3. Select the target model and upload your CSV
4. Choose a saved profile or define column mapping manually
5. Click **Import Now** — history is recorded automatically

### Rolling Back an Import

1. Go to **Import/Export** → **Import History**
2. Find the import you want to undo (filter by `Can Rollback = True`)
3. Click the **↩ Rollback** button
4. Review what will be deleted / restored
5. Check the confirmation box and click **Confirm Rollback**

### Using Saved Profiles

1. After a successful import, click **Save as Profile** on the history record
2. Give it a descriptive name (e.g. "Vendor Pricelist Import")
3. Next time you import, select this profile from the dropdown

---

## Technical Notes

### Models

| Model | Purpose |
|-------|---------|
| `import.export.history` | Master log of each import operation |
| `import.export.history.line` | Per-record snapshot (before/after JSON) |
| `import.export.profile` | Saved column mapping profiles |
| `import.export.export_history` | Log of export operations |

### Rollback Mechanism

Rollback works by storing a JSON snapshot of each affected record's fields **before** the import. On rollback:
- Records created during the import are deleted via `unlink()`
- Records updated during the import are restored via `write(before_snapshot)`

The snapshot only stores fields that were part of the import mapping, not all fields.

### Security

- Regular users can view and rollback **their own** imports only
- System administrators can view and rollback **all** imports
- Profile creation/editing is restricted to administrators

### Extending

To automatically log exports from your custom module, call:

```python
self.env['import.export.export_history'].create({
    'model_id': self.env['ir.model']._get_id('your.model'),
    'file_name': 'export.csv',
    'file_format': 'csv',
    'record_count': len(records),
    'file_data': base64_data,
})
```

---

## Changelog

### 19.0.1.0.0
- Initial release
- Import history with per-record snapshots
- Rollback wizard
- Export history tracking
- Saved import profiles
- Systray panel showing recent imports


## Credits

Developed by: Mohamed Anwar