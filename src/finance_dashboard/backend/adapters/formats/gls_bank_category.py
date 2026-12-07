"""GLS Bank CSV export with the bank's own category (layout seen in December 2026).

The same as the current GLS Bank export, with an extra column "Kategorie" after
"Bemerkung". The bank's category is ignored: the app assigns its own categories.
"""

from finance_dashboard.backend.adapters.formats.gls_bank import COLUMNS, GlsBankFormat

BANK_CATEGORY = "Kategorie"
COLUMNS_WITH_CATEGORY = [
    *COLUMNS[: COLUMNS.index("Bemerkung") + 1],
    BANK_CATEGORY,
    *COLUMNS[COLUMNS.index("Bemerkung") + 1 :],
]

FORMAT = GlsBankFormat("GLS Bank (mit Kategorie)", COLUMNS_WITH_CATEGORY)
