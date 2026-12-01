# Administration, statistics, and reports

This module is integrated into the main Flask app in `sistemaOcorrencias/admin_reports.py`. It uses the canonical schema in `sistemaOcorrencias/BancoDados/scriptSistema.sql` and does not create tables at runtime.

## Included screens

- `/login` — local administrator sign-in with CSRF protection.
- `/admin/tipos` — create, edit, and safely remove occurrence types.
- `/relatorios/` — filter occurrences by date, type, status, and location; review summary cards and groupings; export filtered rows to CSV or PDF.

In the Docker classroom setup, use the demo admin password shown in the root README. The local password is for demonstration only and is not the final group authentication system.

## API routes

- `GET /api/statistics/overview` — filtered occurrence, search, and user aggregates; requires an administrator session.
- `GET /api/reports/occurrences` — filtered occurrence records without CPF; requires an administrator session.
- `GET /api/statistics/summary`, `/types`, `/regions`, and `/timeline?period=mes` — aggregated occurrence data.
- `GET /api/statistics/users` and `/searches` — administrator-only aggregates.
- `GET /api/reports/csv` and `/api/reports/pdf` — administrator-only analytical exports.

The HTML report exports preserve the active filters. CSV values are escaped to prevent spreadsheet formula execution. PDF text is escaped before being rendered.

## Data limits

- The database does not store a user-registration date, so reports show the current user total rather than a monthly registration trend.
- Search statistics use `pesquisa.dataHora`; occurrence statistics use the occurrence date or timestamp.
- Occurrences are grouped by their saved local address. The schema does not store a separate administrative region for an occurrence.
- A type linked to an occurrence or alert cannot be renamed or deleted, preserving the historical record.
