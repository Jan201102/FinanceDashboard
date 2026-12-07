"""Runs the main window on real CSV files in a temporary folder."""

import time
from datetime import date
from functools import partial
from decimal import Decimal

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QCheckBox, QLabel, QMessageBox, QWidget
from test_gls_bank import HEADER, row
from test_gls_bank_2021 import HEADER as HEADER_2021
from test_gls_bank_2021 import row as row_2021

from finance_dashboard.backend.application.errors import InvalidInputError
from finance_dashboard.backend.application.ports import StorageError
from finance_dashboard.backend.domain.analysis import Period
from finance_dashboard.backend.domain.ledger import EntryKind
from finance_dashboard.backend.domain.sharing import SELF
from finance_dashboard.composition import create_repositories, create_services
from finance_dashboard.frontend.account_dialog import AccountDialog
from finance_dashboard.frontend.charts import available_charts
from finance_dashboard.frontend.charts.pie import PieChart
from finance_dashboard.frontend.deduction_dialog import DeductionDialog
from finance_dashboard.frontend.design.controls import Button, IconButton
from finance_dashboard.frontend.design.dialogs import DeleteDialog
from finance_dashboard.frontend.design.display import EmptyState, EnvelopeCard
from finance_dashboard.frontend.design.theme import ThemeMode, theme
from finance_dashboard.frontend.envelope_dialog import EnvelopeDialog
from finance_dashboard.frontend.import_dialog import ImportDialog
from finance_dashboard.frontend.main_window import MainWindow
from finance_dashboard.frontend.name_dialog import NameDialog
from finance_dashboard.frontend.presenters.analysis import (
    PartRow,
    Share,
    create_overview,
)
from finance_dashboard.frontend.presenters.columns import Column
from finance_dashboard.frontend.presenters.envelopes import category_options
from finance_dashboard.frontend.presenters.formatting import parse_amount
from finance_dashboard.frontend.refund_dialog import RefundDialog
from finance_dashboard.frontend.presenters.transactions import TRANSACTION_COLUMNS
from finance_dashboard.frontend.settlement_dialog import SettlementDialog
from finance_dashboard.frontend.repayment_dialog import RepaymentDialog
from finance_dashboard.frontend.share_dialog import ShareDialog
from finance_dashboard.frontend.table import RowTable

# A modal dialog would block a test forever, so the tests replace exec.


@pytest.fixture
def services(tmp_path):
    return create_services(create_repositories(tmp_path / "data"))


@pytest.fixture
def window(qapp, services):
    window = MainWindow(services)
    window.show()
    yield window
    window.close()


def open_import(qapp, window, services, path, format_name):
    dialog = ImportDialog(services.imports, services.accounts.accounts(), window)
    dialog.show()
    dialog.format_box.setCurrentText(format_name)
    dialog.set_file(path)
    deadline = time.monotonic() + 5
    while not dialog.inputs.isEnabled():
        assert time.monotonic() < deadline, "The preview was not loaded."
        qapp.processEvents()
    return dialog


@pytest.fixture
def import_file(qapp, window, services, tmp_path):
    def run(content, format_name="GLS Bank"):
        path = tmp_path / "export.csv"
        encoding = "utf-8" if format_name == "GLS Bank" else "cp1252"
        path.write_text(content, encoding)
        return open_import(qapp, window, services, path, format_name)

    return run


def test_imports_file_and_shows_transactions(window, services, import_file):
    services.accounts.create("Girokonto")
    text = HEADER + row("29.08.2025") + row("28.08.2025", amount="-7,00")
    dialog = import_file(text)
    assert dialog.message_area.text().startswith("Neu: 2 Umsätze.")
    assert not dialog.balance_inputs.isVisible()
    dialog.accept()
    assert not dialog.isVisible()

    window.accounts_view.data_changed.emit()
    assert len(window.transactions_view.table.rows()) == 2
    window.show_view(window.accounts_view)
    (summary,) = window.accounts_view.table.rows()
    assert (summary.account.iban, summary.transaction_count) == ("DE00OWN", 2)

    assert "Bereits vorhanden: 2" in import_file(text).message_area.text()


def test_invalid_file_shows_problems_and_cannot_be_imported(services, import_file):
    services.accounts.create("Girokonto")
    dialog = import_file(HEADER + row() + row(currency="USD"))
    assert [problem.line for problem in dialog.problem_table.rows()] == [3]
    assert dialog.problem_table.isVisible()
    assert not dialog.preview_table.isVisible()
    assert not dialog.action_button.isEnabled()


def test_asks_for_missing_balance(services, import_file):
    services.accounts.create("Girokonto")
    dialog = import_file(HEADER_2021 + row_2021(), "GLS Bank (Umsatzanzeige, 2021)")
    assert dialog.balance_inputs.isVisible()
    assert not dialog.action_button.isEnabled()
    dialog.amount_edit.setText("1.000,00")
    assert dialog.action_button.isEnabled()
    dialog.accept()
    (summary,) = services.accounts.summaries()
    assert summary.balance.amount == 1000


def test_corrects_transfer_and_keeps_selection(window, services, import_file):
    services.accounts.create("Girokonto")
    import_file(HEADER + row() + row("28.08.2025")).accept()
    view = window.transactions_view
    view.data_changed.emit()
    view.table.selectRow(1)
    assert (
        view.actions_button.mark_action.isEnabled()
        and not view.actions_button.unmark_action.isEnabled()
    )
    view.actions_button.mark_action.trigger()
    assert [row.is_transfer for row in view.table.rows()] == [False, True]
    assert [row.is_transfer for row in view.table.selected_rows()] == [True]
    assert (
        view.actions_button.unmark_action.isEnabled()
        and not view.actions_button.mark_action.isEnabled()
    )


def test_selection_follows_sorting(window, services, import_file):
    services.accounts.create("Girokonto")
    import_file(HEADER + row() + row("28.08.2025", amount="-99,00")).accept()
    view = window.transactions_view
    view.data_changed.emit()
    view.table.selectRow(0)
    (selected,) = view.table.selected_rows()
    amount = [c.title for c in TRANSACTION_COLUMNS].index("Betrag")
    view.table.sortByColumn(amount, Qt.SortOrder.AscendingOrder)
    assert view.table.rows()[1] is selected
    assert view.table.selected_rows() == [selected]


def test_filters_accounts(window, services, import_file):
    services.accounts.create("Girokonto")
    import_file(HEADER + row()).accept()
    services.accounts.create("Bar & Co")
    view = window.transactions_view
    view.data_changed.emit()
    giro, cash = view.account_filter.menu().findChildren(QCheckBox)
    cash.click()
    assert view.table.rows() == []
    assert view.count_label.text() == "0 Umsätze"
    giro.click()
    assert len(view.table.rows()) == 1
    giro.click()
    cash.click()
    assert view.account_filter.text() == "Alle Konten"
    assert len(view.table.rows()) == 1


def test_import_without_account_leads_to_accounts(window, warnings):
    window.transactions_view.import_button.click()
    assert warnings == ["Lege zuerst ein Konto an."]
    assert window.current_view() is window.accounts_view


def test_creates_and_renames_account(window, monkeypatch):
    def enter(name):
        def exec_dialog(dialog):
            dialog.name_edit.setText(name)
            dialog.accept()
            return dialog.result()

        monkeypatch.setattr(AccountDialog, "exec", exec_dialog)

    view = window.accounts_view
    window.show_view(view)
    enter(" ")
    view.create_button.click()
    assert view.table.rows() == []
    enter("Girokonto")
    view.create_button.click()
    view.table.selectRow(0)
    enter("Hauptkonto")
    view.edit_button.click()
    assert [summary.account.name for summary in view.table.rows()] == ["Hauptkonto"]


@pytest.mark.parametrize("is_confirmed", [True, False])
def test_deletes_account_only_after_confirmation(
    window, services, monkeypatch, is_confirmed
):
    monkeypatch.setattr(DeleteDialog, "confirmed", lambda dialog: is_confirmed)
    services.accounts.create("Girokonto")
    window.show_view(window.accounts_view)
    window.accounts_view.table.selectRow(0)
    window.accounts_view.delete_button.click()
    assert len(services.accounts.accounts()) == (0 if is_confirmed else 1)


def test_damaged_file_is_shown_and_not_overwritten(qapp, services, tmp_path):
    path = tmp_path / "data" / "accounts.csv"
    path.parent.mkdir()
    path.write_text("kaputt")
    window = MainWindow(services)
    window.show()
    assert "accounts.csv" in window.message_area.text()
    assert path.read_text() == "kaputt"

    path.unlink()
    window.accounts_view.data_changed.emit()
    assert not window.message_area.isVisible()
    window.close()


def test_restores_a_large_selection_with_one_change(window, services, import_file):
    services.accounts.create("Girokonto")
    import_file(HEADER + row() * 50).accept()
    view = window.transactions_view
    view.data_changed.emit()
    view.table.selectAll()
    changes = []
    view.table.selectionModel().selectionChanged.connect(lambda: changes.append(1))
    view.refresh()
    assert len(view.table.selected_rows()) == 50
    assert len(changes) == 1


def test_editing_without_selection_does_nothing(window, services):
    services.accounts.create("Girokonto")
    window.show_view(window.accounts_view)
    window.accounts_view.table.doubleClicked.emit(
        window.accounts_view.table.model().index(0, 0)
    )


def test_canceled_import_dialog_is_deleted(qapp, window, services, monkeypatch):
    services.accounts.create("Girokonto")
    monkeypatch.setattr(ImportDialog, "exec", lambda dialog: 0)
    window.transactions_view.import_button.click()
    qapp.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert window.findChildren(ImportDialog) == []


def choose_category(view, name):
    actions = view.table.category_button.menu().actions()
    next(a for a in actions if a.text().strip() == name).trigger()


def test_assigns_category_in_both_views(window, services, import_file):
    services.accounts.create("Girokonto")
    import_file(HEADER + row() + row("28.08.2025")).accept()
    window.accounts_view.data_changed.emit()
    window.show_view(window.unassigned_view)
    view = window.unassigned_view
    assert not view.table.category_button.isEnabled()
    view.table.selectRow(0)
    choose_category(view, "Konsum")
    assert len(view.table.rows()) == 1

    window.show_view(window.transactions_view)
    view = window.transactions_view
    assert [row.category_name for row in view.table.rows()] == [
        "Konsum",
        "Nicht zugeordnet",
    ]
    view.table.selectRow(0)
    choose_category(view, "Nicht zugeordnet")
    assert {row.category_name for row in view.table.rows()} == {"Nicht zugeordnet"}


def test_transfer_gets_no_category(window, services, import_file):
    services.accounts.create("Girokonto")
    import_file(HEADER + row() + row("28.08.2025")).accept()
    view = window.transactions_view
    view.data_changed.emit()
    view.table.selectRow(0)
    view.actions_button.mark_action.trigger()
    assert not view.table.category_button.isEnabled()
    view.table.selectAll()
    choose_category(view, "Konsum")
    assert [row.category_name for row in view.table.rows()] == ["", "Konsum"]


def test_manages_categories(window, services, monkeypatch):
    def enter(name):
        def exec_dialog(dialog):
            dialog.name_edit.setText(name)
            dialog.accept()
            return dialog.result()

        monkeypatch.setattr(NameDialog, "exec", exec_dialog)

    def shown():
        root = view.tree.invisibleRootItem()
        return {
            root.child(i).text(0): [
                root.child(i).child(j).text(0)
                for j in range(root.child(i).childCount())
            ]
            for i in range(root.childCount())
        }

    view = window.categories_view
    window.show_view(view)
    assert list(shown()) == ["Einkommen", "Konsum", "Lebenshaltung", "Wohnen"]
    view.tree.setCurrentItem(view.tree.topLevelItem(3))
    enter("Miete")
    view.create_sub_button.click()
    assert shown()["Wohnen"] == ["Miete"]
    enter("Zuhause")
    view.rename_button.click()
    assert shown()["Zuhause"] == ["Miete"]

    view.tree.setCurrentItem(view.tree.topLevelItem(3).child(0))
    assert not view.create_sub_button.isEnabled()
    view.tree.setCurrentItem(view.tree.topLevelItem(3))
    monkeypatch.setattr(DeleteDialog, "confirmed", lambda dialog: True)
    view.delete_button.click()
    assert list(shown()) == ["Einkommen", "Konsum", "Lebenshaltung"]


def test_chooses_algorithm(window, services):
    view = window.categories_view
    window.show_view(view)
    assert view.algorithm_box.currentText() == "Wortstatistik"
    view.algorithm_box.setCurrentIndex(1)
    view.algorithm_box.activated.emit(1)
    assert services.categorization.active_algorithm().id == "known_counterparty"
    assert view.algorithm_box.currentText() == "Bekannte Empfänger"


def click_row(table, position, modifier=Qt.KeyboardModifier.NoModifier):
    point = table.visualRect(table.model().index(position, 0)).center()
    QTest.mouseClick(table.viewport(), Qt.MouseButton.LeftButton, modifier, point)
    # Otherwise, Qt considers the modifier key pressed until the next event.
    QTest.keyRelease(table, Qt.Key.Key_Shift, Qt.KeyboardModifier.NoModifier)


def selected_positions(table):
    return sorted(index.row() for index in table.selectionModel().selectedRows())


def test_shift_click_starts_at_the_row_changed_before(window, services, import_file):
    services.accounts.create("Girokonto")
    import_file(HEADER + row() * 20).accept()
    view = window.transactions_view
    view.data_changed.emit()
    click_row(view.table, 5)
    choose_category(view, "Konsum")
    assert selected_positions(view.table) == [5]
    click_row(view.table, 8, Qt.KeyboardModifier.ShiftModifier)
    assert selected_positions(view.table) == [5, 6, 7, 8]


@pytest.fixture
def unassigned_table(window, services, import_file):
    services.accounts.create("Girokonto")
    days = range(29, 9, -1)
    rows = [row(f"{day}.08.2025", amount=f"-{day},00") for day in days]
    import_file(HEADER + "".join(rows)).accept()
    window.accounts_view.data_changed.emit()
    window.show_view(window.unassigned_view)
    return window.unassigned_view.table


def test_next_row_is_selected_if_the_selected_ones_disappear(window, unassigned_table):
    table = unassigned_table
    following = table.rows()[8].id
    click_row(table, 5)
    click_row(table, 7, Qt.KeyboardModifier.ShiftModifier)
    choose_category(window.unassigned_view, "Konsum")
    assert len(table.rows()) == 17
    assert [row.id for row in table.selected_rows()] == [following]
    assert table.currentIndex().row() == 5


def test_last_row_and_empty_table_can_be_reached(window, unassigned_table):
    table = unassigned_table
    table.selectRow(19)
    choose_category(window.unassigned_view, "Konsum")
    assert selected_positions(table) == [18]
    table.selectAll()
    choose_category(window.unassigned_view, "Konsum")
    assert table.rows() == []
    assert not table.category_button.isEnabled()


def test_refresh_does_not_scroll(qapp, window, unassigned_table):
    table = unassigned_table
    table.setColumnWidth(4, 3000)
    window.resize(500, 300)
    qapp.processEvents()
    click_row(table, 1)
    table.verticalScrollBar().setValue(8)
    table.horizontalScrollBar().setValue(3)
    before = table.verticalScrollBar().value(), table.horizontalScrollBar().value()
    assert min(before) > 0
    window.unassigned_view.refresh()
    after = table.verticalScrollBar().value(), table.horizontalScrollBar().value()
    assert after == before


def test_mouse_wheel_does_not_change_the_algorithm(window, services):
    window.show_view(window.categories_view)
    box = window.categories_view.algorithm_box
    event = QWheelEvent(
        QPointF(5, 5),
        QPointF(box.mapToGlobal(QPoint(5, 5))),
        QPoint(),
        QPoint(0, -120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    QApplication.sendEvent(box, event)
    assert services.categorization.active_algorithm().id == "word_statistics"


def test_damaged_settings_do_not_block_other_views(
    window, services, import_file, tmp_path
):
    services.accounts.create("Girokonto")
    import_file(HEADER + row()).accept()
    (tmp_path / "data" / "settings.csv").write_text("kaputt")
    window.accounts_view.data_changed.emit()
    assert "settings.csv" in window.message_area.text()
    assert len(window.transactions_view.table.rows()) == 1


def test_failed_categorization_shows_that_the_import_was_saved(
    qapp, services, import_file, tmp_path, warnings
):
    services.accounts.create("Girokonto")
    dialog = import_file(HEADER + row())
    (tmp_path / "data" / "assignments.csv").write_text("kaputt")
    dialog.accept()
    assert "assignments.csv" in warnings[0]
    deadline = time.monotonic() + 5
    while not dialog.inputs.isEnabled() and time.monotonic() < deadline:
        qapp.processEvents()
    assert "Bereits vorhanden: 1 Umsatz" in dialog.message_area.text()


def test_failed_import_keeps_the_entered_balance(
    qapp, services, import_file, tmp_path, warnings
):
    services.accounts.create("Girokonto")
    dialog = import_file(HEADER_2021 + row_2021(), "GLS Bank (Umsatzanzeige, 2021)")
    dialog.amount_edit.setText("1.234,56")
    path = tmp_path / "data" / "assignments.csv"
    path.write_text("kaputt")
    dialog.accept()
    deadline = time.monotonic() + 5
    while not dialog.inputs.isEnabled() and time.monotonic() < deadline:
        qapp.processEvents()
    assert parse_amount(dialog.amount_edit.text()) == Decimal("1234.56")
    path.unlink()
    dialog.accept()
    assert not dialog.isVisible()


def test_account_errors_are_shown_at_the_input(window, services, warnings):
    services.accounts.create("Girokonto", "DE00OWN")
    dialog = AccountDialog(services.accounts.create, None, window)
    name, iban = dialog.name_edit, dialog.iban_edit
    dialog.accept()
    assert (name.property("invalid"), iban.property("invalid")) == (True, False)
    name.setText("Tagesgeld")
    iban.setText("DE00 OWN")
    dialog.accept()
    assert (name.property("invalid"), iban.property("invalid")) == (False, True)
    iban.clear()
    dialog.accept()
    assert dialog.result() == 1
    assert warnings == []


def test_income_is_green_and_category_has_a_dot(window, services, import_file):
    services.accounts.create("Girokonto")
    import_file(HEADER + row(amount="5,00") + row("28.08.2025")).accept()
    view = window.transactions_view
    view.data_changed.emit()
    model = view.table.model()
    titles = [
        model.headerData(column, Qt.Orientation.Horizontal)
        for column in range(model.columnCount())
    ]
    amount, category = titles.index("Betrag"), titles.index("Kategorie")
    foreground = Qt.ItemDataRole.ForegroundRole
    green = model.index(0, amount).data(foreground)
    assert green.name().upper() == theme.colors.positive
    assert model.index(0, amount).data().startswith("+")
    assert model.index(1, amount).data(foreground) is None
    decoration = Qt.ItemDataRole.DecorationRole
    assert not model.index(0, category).data(decoration).isNull()
    assert model.index(0, amount).data(decoration) is None


def test_empty_views_say_what_to_do(window, services, import_file):
    view = window.transactions_view
    assert view.empty_card.isVisible() and not view.content_card.isVisible()
    window.show_view(window.accounts_view)
    assert window.accounts_view.empty_card.isVisible()
    services.accounts.create("Girokonto")
    import_file(HEADER + row()).accept()
    window.accounts_view.data_changed.emit()
    assert not window.accounts_view.empty_card.isVisible()
    window.show_view(view)
    assert view.content_card.isVisible() and not view.empty_card.isVisible()


def test_all_views_follow_the_theme(qapp, window, services, import_file):
    services.accounts.create("Girokonto")
    import_file(HEADER + row()).accept()
    try:
        for mode in (ThemeMode.DARK, ThemeMode.LIGHT):
            theme.set_mode(mode)
            window.accounts_view.data_changed.emit()
            for position in range(window.pages.count()):
                window.sidebar.setCurrentRow(position)
                assert not window.grab().isNull()
    finally:
        theme.set_mode(ThemeMode.LIGHT)


@pytest.fixture
def purchase_and_refund(window, services, import_file):
    """A purchase in July and its partial refund in August, plus rent in August."""
    services.accounts.create("Girokonto")
    rows = [
        row("10.07.2025", amount="-60,00"),
        row("12.08.2025", amount="25,00"),
        row("01.08.2025", amount="-800,00"),
    ]
    import_file(HEADER + "".join(rows)).accept()
    categories = {c.name: c.id for c in services.categories.categories()}
    entries = {e.transaction.details.amount: e for e in services.ledger.entries()}
    services.categorization.set_category(
        {entries[Decimal("-60.00")].transaction.id}, categories["Konsum"]
    )
    services.categorization.set_category(
        {entries[Decimal("-800.00")].transaction.id}, categories["Wohnen"]
    )
    window.accounts_view.data_changed.emit()
    return entries


def test_links_and_unlinks_a_refund(window, monkeypatch, purchase_and_refund):
    def exec_dialog(dialog):
        assert len(dialog.table.rows()) == 2
        dialog.accept()
        return dialog.result()

    monkeypatch.setattr(RefundDialog, "exec", exec_dialog)
    view = window.transactions_view
    view.table.selectRow(0)
    assert view.table.selected_rows()[0].details.amount == Decimal("25.00")
    assert view.actions_button.link_refund_action.isEnabled()
    view.actions_button.link_refund_action.trigger()
    (refund,) = view.table.selected_rows()
    assert (refund.entry.kind, refund.category_name) == (EntryKind.REFUND, "Wohnen")
    assert view.actions_button.unlink_refund_action.isEnabled()
    assert not view.table.category_button.isEnabled()
    view.actions_button.unlink_refund_action.trigger()
    assert view.table.selected_rows()[0].entry.kind is EntryKind.INCOME


def test_splits_a_refund_between_two_purchases(
    window, services, monkeypatch, purchase_and_refund
):
    def exec_dialog(dialog):
        # The most likely purchase is chosen and gets the whole refund.
        assert [edit.text() for edit in dialog._amount_edits.values()] == ["25,00"]
        other = next(
            position
            for position, candidate in enumerate(dialog.table.rows())
            if candidate.entry.transaction.id not in dialog._amount_edits
        )
        assert sorted(row_.category_name for row_ in dialog.table.rows()) == [
            "Konsum",
            "Wohnen",
        ]
        # Clicking anywhere in the row checks it.
        dialog.table.clicked.emit(dialog.table.model().index(other, 2))
        edits = list(dialog._amount_edits.values())
        # Nothing of the refund is left for the second purchase.
        assert sorted(edit.text() for edit in edits) == ["", "25,00"]
        # Sorting keeps the checks and the order of the amounts.
        checked = dialog.table.checked_ids()
        dialog.table.sortByColumn(5, Qt.SortOrder.DescendingOrder)
        dialog.table.sortByColumn(5, Qt.SortOrder.AscendingOrder)
        assert dialog.table.checked_ids() == checked
        assert list(dialog._amount_edits.values()) == edits
        edits[0].setText("10,00")
        edits[1].setText("20,00")
        assert "zu viel" in dialog.sum_label.text()
        dialog.accept()
        assert dialog.result() == 0
        edits[1].setText("15,00")
        assert "ganze Betrag" in dialog.sum_label.text()
        dialog.accept()
        return dialog.result()

    monkeypatch.setattr(RefundDialog, "exec", exec_dialog)
    view = window.transactions_view
    view.table.selectRow(0)
    view.actions_button.link_refund_action.trigger()
    (refund,) = view.table.selected_rows()
    assert (refund.entry.kind, refund.category_name) == (
        EntryKind.REFUND,
        "Mehrere Kategorien",
    )
    assert len(services.refunds.parts_of(refund.id)) == 2

    def reopen(dialog):
        # Linked parts are chosen again with their amounts.
        texts = sorted(edit.text() for edit in dialog._amount_edits.values())
        assert texts == ["10,00", "15,00"]
        return 0

    monkeypatch.setattr(RefundDialog, "exec", reopen)
    view.actions_button.link_refund_action.trigger()


def test_links_and_unlinks_a_deduction(window, services, import_file, monkeypatch):
    services.accounts.create("Girokonto")
    rows = [
        row("03.08.2025", amount="20,00"),
        row("05.08.2025", amount="20,00"),
        row("10.08.2025", amount="-20,00"),
    ]
    import_file(HEADER + "".join(rows)).accept()
    window.accounts_view.data_changed.emit()

    def exec_dialog(dialog):
        assert not dialog.action_button.isEnabled()
        dialog.table.setCurrentIndex(dialog.table.model().index(0, 1))
        QTest.keyClick(dialog.table, Qt.Key.Key_Space)
        dialog.table.toggle(1)
        # The first chosen income gets the whole deduction, the second nothing.
        edits = list(dialog._amount_edits.values())
        assert [edit.text() for edit in edits] == ["20,00", ""]
        assert dialog.action_button.isEnabled()
        dialog.accept()
        assert "12,50" in dialog.amounts_field._message.text()
        edits[0].setText("10,00")
        edits[1].setText("10,00")
        assert "ganze Betrag" in dialog.sum_label.text()
        dialog.accept()
        return dialog.result()

    monkeypatch.setattr(DeductionDialog, "exec", exec_dialog)
    view = window.transactions_view
    view.table.selectRow(0)
    assert view.table.selected_rows()[0].details.amount == Decimal("-20.00")
    assert view.actions_button.link_deduction_action.isEnabled()
    assert not view.actions_button.link_refund_action.isEnabled()
    view.actions_button.link_deduction_action.trigger()
    (deduction,) = view.table.selected_rows()
    assert (deduction.entry.kind, deduction.category_name) == (EntryKind.DEDUCTION, "")
    assert len(services.deductions.parts_of(deduction.id)) == 2
    assert not view.table.category_button.isEnabled()
    assert view.actions_button.unlink_deduction_action.isEnabled()
    view.actions_button.unlink_deduction_action.trigger()
    assert view.table.selected_rows()[0].entry.kind is EntryKind.EXPENSE


def test_linked_transactions_cannot_be_marked_as_transfer(
    window, services, purchase_and_refund
):
    refund = purchase_and_refund[Decimal("25.00")].transaction.id
    purchase = purchase_and_refund[Decimal("-60.00")].transaction.id
    services.refunds.link(refund, {purchase: Decimal("25.00")})
    window.accounts_view.data_changed.emit()
    view = window.transactions_view
    view.table.selectRow(0)
    assert view.table.selected_rows()[0].entry.kind is EntryKind.REFUND
    assert not view.actions_button.mark_action.isEnabled()
    position = [row.id for row in view.table.rows()].index(purchase)
    view.table.selectRow(position)
    assert view.table.selected_rows()[0].entry.kind is EntryKind.EXPENSE
    assert not view.actions_button.mark_action.isEnabled()


def test_the_backend_explains_why_a_linked_transaction_is_no_transfer(
    services, purchase_and_refund
):
    refund = purchase_and_refund[Decimal("25.00")].transaction.id
    purchase = purchase_and_refund[Decimal("-60.00")].transaction.id
    services.refunds.link(refund, {purchase: Decimal("25.00")})
    with pytest.raises(InvalidInputError, match="Erstattung"):
        services.ledger.set_transfer({purchase}, True)


def test_analysis_shows_the_month_of_the_latest_transaction(
    window, services, purchase_and_refund
):
    view = window.analysis_view.spending
    window.show_view(window.analysis_view)
    assert view.period == Period(2025, 8)
    assert view.chart_area.currentWidget() is not None
    assert view.not_drawn_table.isHidden()

    view.period_switcher.moved.emit(-1)
    assert view.period == Period(2025, 7)
    view.unit_control._group.button(2).click()
    assert view.period == Period(2025)
    assert view.period_switcher._text.text() == "2025"


def refund_completely(window, services, import_file, purchase_and_refund):
    """Refund a new purchase in August completely, which leaves Konsum at zero."""
    import_file(HEADER + row("05.08.2025", amount="-25,00")).accept()
    purchase = next(
        e.transaction.id
        for e in services.ledger.entries()
        if e.transaction.details.amount == Decimal("-25.00")
    )
    konsum = next(c.id for c in services.categories.categories() if c.name == "Konsum")
    services.categorization.set_category({purchase}, konsum)
    refund = purchase_and_refund[Decimal("25.00")].transaction.id
    services.refunds.link(refund, {purchase: Decimal("25.00")})
    window.accounts_view.data_changed.emit()


def test_category_without_spending_is_listed_beside_the_chart(
    window, services, import_file, purchase_and_refund
):
    refund_completely(window, services, import_file, purchase_and_refund)
    view = window.analysis_view.spending
    window.show_view(window.analysis_view)
    assert [share.name for share in view.not_drawn_table.rows()] == ["Konsum"]
    assert not view.not_drawn_table.isHidden()


def test_clicking_a_category_shows_its_parts(window, services, purchase_and_refund):
    home = next(c for c in services.categories.categories() if c.name == "Wohnen")
    view = window.analysis_view.spending
    window.show_view(window.analysis_view)
    view.select(home.id)
    assert not view.detail_card.isHidden()
    assert [row.name for row in view.detail_table.rows()] == ["Ohne Unterkategorie"]
    view.period_switcher.moved.emit(-1)
    assert view.detail_card.isHidden()


def test_clicking_a_part_in_the_chart_shows_its_transactions(
    window, services, purchase_and_refund
):
    home = next(c for c in services.categories.categories() if c.name == "Wohnen")
    view = window.analysis_view.spending
    window.show_view(window.analysis_view)
    view.chart_area.currentWidget().part_clicked.emit(
        next(
            i
            for i, s in enumerate(create_overview(view._totals).shares)
            if s.key == home.id
        ),
        0,
    )
    assert not view.detail_card.isHidden()
    assert [row.name for row in view.detail_table.selected_rows()] == [
        "Ohne Unterkategorie"
    ]
    assert not view.transactions_card.isHidden()


def test_a_part_clicked_in_the_chart_is_the_only_selected_row(
    window, services, purchase_and_refund
):
    home = next(c for c in services.categories.categories() if c.name == "Wohnen")
    rent = services.categories.create("Miete", home.id)
    power = services.categories.create("Strom", home.id)
    entries = {e.transaction.details.amount: e for e in services.ledger.entries()}
    services.categorization.set_category(
        {entries[Decimal("-800.00")].transaction.id}, rent.id
    )
    services.categorization.set_category(
        {entries[Decimal("-60.00")].transaction.id}, power.id
    )
    view = window.analysis_view.spending
    window.show_view(window.analysis_view)
    view.unit_control._group.button(2).click()  # the year, with both parts
    view.select(home.id, rent.id)
    # Ctrl, as if the user held it while clicking the ring.
    ctrl = Qt.KeyboardModifier.ControlModifier
    QTest.keyPress(view.detail_table, Qt.Key.Key_Control, ctrl)
    try:
        view.select(home.id, power.id)
    finally:
        QTest.keyRelease(view.detail_table, Qt.Key.Key_Control)
    assert [row.category_id for row in view.detail_table.selected_rows()] == [power.id]


# Spare height and a scroll bar that appears used to resize the ring.
@pytest.mark.parametrize("size", [(1600, 1000), (1400, 700)])
def test_ring_keeps_its_size_when_details_open(
    qapp, window, services, purchase_and_refund, size
):
    home = next(c for c in services.categories.categories() if c.name == "Wohnen")
    view = window.analysis_view.spending
    window.resize(*size)
    window.show_view(window.analysis_view)
    qapp.processEvents()
    ring = view.chart_area.currentWidget()._view
    before = (ring.size(), view.chart_area.height())
    view.select(home.id, home.id)
    qapp.processEvents()
    assert not view.transactions_card.isHidden()
    assert (ring.size(), view.chart_area.height()) == before


def test_opening_another_category_selects_none_of_its_parts(
    window, services, purchase_and_refund
):
    home = next(c for c in services.categories.categories() if c.name == "Wohnen")
    view = window.analysis_view.spending
    window.show_view(window.analysis_view)
    view.unit_control._group.button(2).click()  # the year, with Konsum in July
    fun = next(c for c in services.categories.categories() if c.name == "Konsum")
    view.select(home.id, home.id)
    assert view.detail_table.selected_rows()
    view.select(fun.id)
    assert view.detail_table.selected_rows() == []
    assert view.transactions_card.isHidden()


def test_empty_period_says_what_to_do(window, services, purchase_and_refund):
    view = window.analysis_view.spending
    window.show_view(window.analysis_view)
    view.period_switcher.moved.emit(1)
    assert isinstance(view.chart_area.currentWidget(), EmptyState)


def test_pie_chart_reports_clicks_with_the_category_key(qapp):
    shares = [
        Share("home", "Wohnen", Decimal("10"), 0),
        Share(None, "Offen", Decimal("5"), None),
    ]
    clicked = []
    widget = PieChart().create(shares, lambda *args: clicked.append(args))
    widget.category_clicked.emit(1)
    assert clicked == [(None, None)]
    assert isinstance(available_charts()[0], PieChart)


HOME_WITH_PARTS = Share(
    "home",
    "Wohnen",
    Decimal("90"),
    0,
    (
        PartRow("Miete", Decimal("80"), "rent"),
        PartRow("Strom", Decimal("20"), "power"),
        PartRow("Ohne Unterkategorie", Decimal("-10"), "home"),
    ),
)


def test_pie_chart_reports_clicks_on_a_part_with_its_category(qapp):
    clicked = []
    widget = PieChart().create([HOME_WITH_PARTS], lambda *args: clicked.append(args))
    widget.part_clicked.emit(0, 1)
    assert clicked == [("home", "power")]


def test_outer_ring_fills_the_angle_of_its_category(qapp):
    shares = [HOME_WITH_PARTS, Share(None, "Offen", Decimal("10"), None)]
    widget = PieChart().create(shares, lambda *args: None)
    # The negative part is not drawn, so the others are scaled down to 90.
    drawn = [s.value() for s in widget._outer.slices()]
    assert drawn == pytest.approx([72, 18, 10])
    assert [s.label() for s in widget._outer.slices()] == ["Miete", "Strom", "Offen"]


def test_outer_ring_names_the_main_category_for_its_own_spending(qapp):
    share = Share(
        "home",
        "Wohnen",
        Decimal("30"),
        0,
        (
            PartRow("Miete", Decimal("20"), "rent"),
            PartRow("Ohne Unterkategorie", Decimal("10"), "home"),
        ),
    )
    widget = PieChart().create([share], lambda *args: None)
    assert [s.label() for s in widget._outer.slices()] == ["Miete", "Wohnen"]


def test_switch_is_hidden_without_any_subcategory(qapp):
    share = Share(
        "home",
        "Wohnen",
        Decimal("5"),
        0,
        (PartRow("Ohne Unterkategorie", Decimal("5"), "home"),),
    )
    widget = PieChart().create([share], lambda *args: None)
    assert widget.parts_switch.isHidden()


def test_switch_is_shown_for_a_single_subcategory(qapp):
    share = Share(
        "home", "Wohnen", Decimal("5"), 0, (PartRow("Miete", Decimal("5"), "rent"),)
    )
    widget = PieChart().create([share], lambda *args: None)
    assert not widget.parts_switch.isHidden()


def test_legend_lists_only_main_categories(qapp):
    widget = PieChart().create([HOME_WITH_PARTS], lambda *args: None)
    widget.parts_switch.click()
    buttons = [b for b in widget.findChildren(Button) if b.property("legend")]
    assert [b.text() for b in buttons] == ["Wohnen"]


def test_hovering_a_slice_highlights_its_legend_row_and_back(qapp):
    shares = [HOME_WITH_PARTS, Share(None, "Offen", Decimal("10"), None)]
    widget = PieChart().create(shares, lambda *args: None)
    widget.parts_switch.click()
    home, offen_row = widget._main_buttons
    miete, strom, offen = widget._outer.slices()
    before = [s.brush().color() for s in widget._outer.slices()]
    miete.hovered.emit(True)
    # The others fade. The part keeps its shape, so the mouse stays on it.
    assert miete.brush().color() == before[0]
    assert strom.brush().color() != before[1]
    assert not miete.isExploded()
    # A part highlights the row of its category.
    assert home.property("highlighted")
    assert not offen_row.property("highlighted")
    miete.hovered.emit(False)
    assert [s.brush().color() for s in widget._outer.slices()] == before
    assert not home.property("highlighted")


def test_only_parts_are_highlighted_on_hover(qapp):
    shares = [HOME_WITH_PARTS, Share(None, "Offen", Decimal("10"), None)]
    widget = PieChart().create(shares, lambda *args: None)
    widget.parts_switch.click()
    inner_home = widget._series.slices()[0]
    miete, strom, offen = widget._outer.slices()
    before = [s.brush().color() for s in widget._outer.slices()]
    # A main category, in the inner ring, in the legend, or as the plain outer
    # slice of a category without parts.
    inner_home.hovered.emit(True)
    offen.hovered.emit(True)
    QApplication.sendEvent(widget._main_buttons[0], QEvent(QEvent.Type.Enter))
    assert [s.brush().color() for s in widget._outer.slices()] == before
    assert not widget._main_buttons[0].property("highlighted")


def test_outer_ring_is_off_until_switched_on_and_stays_on(qapp):
    chart = PieChart()
    widget = chart.create([HOME_WITH_PARTS], lambda *args: None)
    assert not widget.parts_visible()
    assert not widget.parts_switch.isHidden()
    widget.parts_switch.click()
    assert widget.parts_visible()
    assert chart.create([HOME_WITH_PARTS], lambda *args: None).parts_visible()


def test_outer_ring_is_off_where_its_switch_is_hidden(qapp):
    chart = PieChart()
    chart.show_parts = True
    own_only = Share(
        "home",
        "Wohnen",
        Decimal("5"),
        0,
        (PartRow("Ohne Unterkategorie", Decimal("5"), "home"),),
    )
    widget = chart.create([own_only], lambda *args: None)
    assert widget.parts_switch.isHidden()
    assert not widget.parts_visible()
    # The wish stays for the next period with subcategories.
    assert chart.create([HOME_WITH_PARTS], lambda *args: None).parts_visible()


def test_every_view_has_its_own_charts(qapp):
    first, second = available_charts()[0], available_charts()[0]
    assert first is not second
    first.show_parts = True
    assert not second.show_parts


def test_switch_is_hidden_without_parts(qapp):
    widget = PieChart().create(
        [Share(None, "Offen", Decimal("5"), None)], lambda *args: None
    )
    assert widget.parts_switch.isHidden()


def test_actions_button_is_disabled_without_selection(window, services, import_file):
    services.accounts.create("Girokonto")
    import_file(HEADER + row()).accept()
    view = window.transactions_view
    view.data_changed.emit()
    view.table.clearSelection()
    assert not view.actions_button.isEnabled()
    view.table.selectRow(0)
    assert view.actions_button.isEnabled()


def test_legend_shows_an_ampersand(qapp):
    shares = [Share("a", "Essen & Trinken", Decimal("10"), 0)]
    widget = PieChart().create(shares, lambda *args: None)
    buttons = [b for b in widget.findChildren(Button) if b.property("legend")]
    assert [b.text() for b in buttons] == ["Essen && Trinken"]


@pytest.mark.parametrize("chart", available_charts(), ids=lambda chart: chart.name)
def test_every_chart_draws_shares_and_reports_their_key(qapp, chart):
    shares = [Share("home", "Wohnen", Decimal("10"), 0)]
    assert chart.name
    assert isinstance(chart.create(shares, lambda *args: None), QWidget)


def test_switching_back_from_the_year_keeps_the_month(window, purchase_and_refund):
    view = window.analysis_view.spending
    window.show_view(window.analysis_view)
    years, months = view.unit_control._group.button(2), view.unit_control._group.button(
        0
    )
    years.click()
    months.click()
    assert view.period == Period(2025, 8)


def test_category_beside_the_chart_can_be_opened(
    window, services, import_file, purchase_and_refund
):
    refund_completely(window, services, import_file, purchase_and_refund)
    view = window.analysis_view.spending
    window.show_view(window.analysis_view)
    view.not_drawn_table.selectRow(0)
    view.not_drawn_table.activated.emit(view.not_drawn_table.model().index(0, 0))
    assert view.detail_title.text().startswith("Konsum")


def test_analysis_moves_to_the_first_imported_data(window, services, import_file):
    view = window.analysis_view.spending
    window.show_view(window.analysis_view)
    services.accounts.create("Girokonto")
    import_file(HEADER + row("15.03.2021")).accept()
    window.accounts_view.data_changed.emit()
    assert view.period == Period(2021, 3)


def test_mixed_selection_with_a_refund_can_be_marked(
    window, services, purchase_and_refund
):
    refund = purchase_and_refund[Decimal("25.00")].transaction.id
    purchase = purchase_and_refund[Decimal("-60.00")].transaction.id
    services.refunds.link(refund, {purchase: Decimal("25.00")})
    window.accounts_view.data_changed.emit()
    view = window.transactions_view
    view.table.selectAll()
    rent = purchase_and_refund[Decimal("-800.00")].transaction.id
    for position, row_ in enumerate(view.table.rows()):
        if row_.id == purchase:
            view.table.selectionModel().select(
                view.table.model().index(position, 0),
                view.table.selectionModel().SelectionFlag.Deselect
                | view.table.selectionModel().SelectionFlag.Rows,
            )
    view.actions_button.mark_action.trigger()
    kinds = {row_.id: row_.entry.kind for row_ in view.table.rows()}
    assert kinds[rent] is EntryKind.TRANSFER
    assert kinds[refund] is EntryKind.REFUND


def test_creates_edits_and_deletes_an_envelope(
    window, services, monkeypatch, purchase_and_refund
):
    def fill(name, budget, category_names):
        def exec_dialog(dialog):
            dialog.name_edit.setText(name)
            dialog.budget_edit.setText(budget)
            for item in dialog._items():
                if item.text(0) in category_names:
                    item.setCheckState(0, Qt.CheckState.Checked)
            dialog.accept()
            return dialog.result()

        monkeypatch.setattr(EnvelopeDialog, "exec", exec_dialog)

    def card_button(name, action):
        buttons = [
            view.grid.itemAt(i).widget().findChildren(IconButton)
            for i in range(view.grid.count())
        ]
        return next(
            button
            for card_buttons in buttons
            for button in card_buttons
            if button.toolTip() == f"Umschlag „{name}“ {action}"
        )

    view = window.envelopes_view
    window.show_view(view)
    assert view.empty_card.isVisible()
    assert view.period == Period(2025, 8)

    fill("Wohnen", "900", {"Wohnen"})
    view.empty_card.findChild(Button).click()
    fill("Freizeit", "40", {"Konsum"})
    view.create_button.click()
    cards = [view.grid.itemAt(i).widget() for i in range(view.grid.count())]
    assert [type(card) for card in cards] == [EnvelopeCard, EnvelopeCard]
    assert not view.empty_card.isVisible()

    status_home, status_fun = services.envelopes.month(2025, 8)
    assert status_home.remaining == Decimal("100.00")
    view.period_switcher.moved.emit(-1)
    assert view.period == Period(2025, 7)
    view.period_switcher.moved.emit(1)

    fill("Freizeit", "70", set())
    card_button("Freizeit", "bearbeiten").click()
    assert services.envelopes.month(2025, 8)[1].envelope.budget == Decimal("70")

    monkeypatch.setattr(DeleteDialog, "confirmed", lambda dialog: True)
    card_button("Wohnen", "löschen").click()
    assert [s.envelope.name for s in services.envelopes.month(2025, 8)] == ["Freizeit"]


def test_envelope_dialog_shows_errors_at_the_inputs(window, services):
    services.envelopes.create(
        services.envelopes.new_id(),
        "Essen",
        Decimal("100"),
        {services.categories.categories()[0].id},
    )
    dialog = EnvelopeDialog(partial(services.envelopes.create, "new"), None, [], window)
    dialog.name_edit.setText("Neu")
    dialog.budget_edit.setText("abc")
    dialog.accept()
    assert dialog.budget_edit.property("invalid") is True
    dialog.budget_edit.setText("10")
    dialog.accept()
    assert dialog.category_tree.property("invalid") is True
    assert dialog.result() == 0


def test_envelope_accounts_are_kept(window, services, purchase_and_refund):
    services.accounts.create("Kreditkarte")
    view = window.envelopes_view
    window.show_view(view)
    giro, card = view.account_filter.menu().findChildren(QCheckBox)
    card.click()
    card_id = next(
        a.id for a in services.accounts.accounts() if a.name == "Kreditkarte"
    )
    assert services.envelopes.account_ids() == {card_id}
    window.show_view(window.transactions_view)
    window.show_view(view)
    assert view.account_filter.selected_ids() == {card_id}


def test_subcategory_of_another_envelope_can_get_its_own(window, services):
    home = next(c for c in services.categories.categories() if c.name == "Wohnen")
    power = services.categories.create("Strom", home.id)
    services.envelopes.create(
        services.envelopes.new_id(), "Wohnen", Decimal("900"), {home.id}
    )
    options = category_options(
        services.categories.categories(), services.envelopes.envelopes(), None
    )
    dialog = EnvelopeDialog(
        partial(services.envelopes.create, "new"), None, options, window
    )
    items = {item.data(0, Qt.ItemDataRole.UserRole): item for item in dialog._items()}
    assert items[home.id].data(0, Qt.ItemDataRole.CheckStateRole) is None
    items[power.id].setCheckState(0, Qt.CheckState.Checked)
    assert dialog.chosen_category_ids() == {power.id}


def test_deleting_a_category_names_the_envelopes_it_leaves(
    window, services, monkeypatch, purchase_and_refund
):
    home = next(c for c in services.categories.categories() if c.name == "Wohnen")
    services.envelopes.create(
        services.envelopes.new_id(), "Miete", Decimal("900"), {home.id}
    )
    questions = []

    def confirmed(dialog):
        questions.append(dialog.informativeText())
        return True

    monkeypatch.setattr(DeleteDialog, "confirmed", confirmed)
    view = window.categories_view
    window.show_view(view)
    view.tree.setCurrentItem(next(i for i in view._items() if i.text(0) == "Wohnen"))
    view.delete_button.click()
    assert "„Miete“ zählt sie dann nicht mehr" in questions[0]
    window.show_view(window.envelopes_view)
    texts = [w.text() for w in window.envelopes_view.grid_widget.findChildren(QLabel)]
    assert "Keine Kategorien mehr. Bearbeite den Umschlag." in texts


def test_canceled_envelope_dialog_shows_a_partly_saved_envelope(
    window, services, monkeypatch
):
    view = window.envelopes_view
    window.show_view(view)
    # Saving the categories fails once, e.g. because the file is open in Excel.
    links = services.envelopes._envelope_categories

    def fail(items):
        monkeypatch.undo()
        raise StorageError("envelope_categories.csv: gesperrt")

    monkeypatch.setattr(links, "save", fail)

    def exec_dialog(dialog):
        dialog.name_edit.setText("Essen")
        dialog.budget_edit.setText("100")
        next(iter(dialog._items())).setCheckState(0, Qt.CheckState.Checked)
        dialog.accept()
        return 0

    with pytest.MonkeyPatch.context() as dialogs:
        dialogs.setattr(EnvelopeDialog, "exec", exec_dialog)
        dialogs.setattr(QMessageBox, "warning", lambda *args: None)
        view.empty_card.findChild(Button).click()
    assert view.grid.count() == 1


@pytest.fixture
def trip(window, services, purchase_and_refund):
    group = services.sharing.create_group("Urlaub")
    erika = services.sharing.add_person(group.id, "Erika")
    window.accounts_view.data_changed.emit()
    return group, erika


def select(view, transaction_id):
    position = [row.id for row in view.table.rows()].index(transaction_id)
    view.table.selectRow(position)


def test_shares_a_payment_equally_and_by_amount(
    window, services, monkeypatch, purchase_and_refund, trip
):
    group, erika = trip
    rent = purchase_and_refund[Decimal("-800.00")].transaction.id
    view = window.transactions_view
    select(view, rent)
    assert view.actions_button.share_action.isEnabled()

    monkeypatch.setattr(ShareDialog, "exec", lambda dialog: dialog.accept() or 1)
    view.actions_button.share_action.trigger()
    shared = next(r for r in view.table.rows() if r.id == rent)
    assert shared.entry.own_amount == Decimal("-400.00")
    assert services.sharing.debts(group.id)[0].open == Decimal("400.00")

    def by_amount(dialog):
        assert dialog.chosen_ids() == ["", erika.id]
        dialog.mode_control._group.button(1).click()
        dialog._amount_edits[""].setText("500")
        dialog._amount_edits[erika.id].setText("200")
        dialog.accept()
        assert "fehlen" in dialog.amounts_field._message.text()
        dialog._amount_edits[erika.id].setText("300")
        dialog.accept()
        return dialog.result()

    monkeypatch.setattr(ShareDialog, "exec", by_amount)
    select(view, rent)
    view.actions_button.share_action.trigger()
    assert services.sharing.debts(group.id)[0].open == Decimal("300.00")
    select(view, rent)
    view.actions_button.unshare_action.trigger()
    assert services.sharing.debts(group.id)[0].open == 0


def test_existing_shares_are_shown_only_for_their_group(
    window, services, monkeypatch, purchase_and_refund, trip
):
    group, erika = trip
    other = services.sharing.create_group("WG")
    services.sharing.add_person(other.id, "Max")
    rent = purchase_and_refund[Decimal("-800.00")].transaction.id
    services.sharing.share(rent, group.id, [erika.id])
    window.accounts_view.data_changed.emit()
    view = window.transactions_view

    def switch_group(dialog):
        assert dialog.chosen_ids() == [erika.id]
        dialog.group_box.setCurrentIndex(dialog.group_box.findData(other.id))
        assert len(dialog.chosen_ids()) == 2
        assert dialog._amount_edits[""].text() == ""
        return 0

    monkeypatch.setattr(ShareDialog, "exec", switch_group)
    select(view, rent)
    view.actions_button.share_action.trigger()


def test_a_split_by_one_cent_reopens_as_entered_amounts(
    window, services, monkeypatch, purchase_and_refund, trip
):
    group, erika = trip
    rent = purchase_and_refund[Decimal("-800.00")].transaction.id
    amounts = {"": Decimal("399.99"), erika.id: Decimal("400.01")}
    services.sharing.share(rent, group.id, ["", erika.id], amounts)
    window.accounts_view.data_changed.emit()
    view = window.transactions_view
    seen = []
    monkeypatch.setattr(
        ShareDialog, "exec", lambda dialog: seen.append(dialog.mode_control.selected())
    )
    select(view, rent)
    view.actions_button.share_action.trigger()
    assert seen == [1]


def test_sharing_with_nobody_asks_for_a_person(
    window, monkeypatch, purchase_and_refund, trip
):
    rent = purchase_and_refund[Decimal("-800.00")].transaction.id
    view = window.transactions_view

    def nobody(dialog):
        dialog.mode_control._group.button(1).click()
        for box in dialog._boxes.values():
            box.setChecked(False)
        dialog.accept()
        assert "mindestens eine Person" in dialog.people_field._message.text()
        return dialog.result()

    monkeypatch.setattr(ShareDialog, "exec", nobody)
    select(view, rent)
    view.actions_button.share_action.trigger()


def test_repayment_dialog_shows_the_current_person(
    window, services, monkeypatch, purchase_and_refund, trip
):
    group, erika = trip
    other = services.sharing.create_group("WG")
    max_ = services.sharing.add_person(other.id, "Max")
    incoming = purchase_and_refund[Decimal("25.00")].transaction.id
    services.sharing.repay(incoming, other.id, max_.id)
    window.accounts_view.data_changed.emit()
    view = window.transactions_view
    seen = []
    monkeypatch.setattr(
        RepaymentDialog,
        "exec",
        lambda dialog: seen.append(
            (dialog.group_box.currentData(), dialog.person_box.currentData())
        ),
    )
    select(view, incoming)
    view.actions_button.repay_action.trigger()
    assert seen == [(other.id, max_.id)]


def test_own_part_is_empty_for_transfers_and_repayments(
    window, services, purchase_and_refund, trip
):
    group, erika = trip
    incoming = purchase_and_refund[Decimal("25.00")].transaction.id
    services.sharing.repay(incoming, group.id, erika.id)
    window.accounts_view.data_changed.emit()
    row_ = next(r for r in window.transactions_view.table.rows() if r.id == incoming)
    assert texts_of(row_)["Eigener Anteil"] == ""


def test_marks_only_the_unlinked_transactions_as_transfer(
    window, services, purchase_and_refund, trip
):
    group, erika = trip
    rent = purchase_and_refund[Decimal("-800.00")].transaction.id
    services.sharing.share(rent, group.id, [erika.id])
    window.accounts_view.data_changed.emit()
    view = window.transactions_view
    view.table.selectAll()
    view.actions_button.mark_action.trigger()
    kinds = {row.id: row.entry.kind for row in view.table.rows()}
    assert kinds[rent] is EntryKind.EXPENSE
    assert EntryKind.TRANSFER in kinds.values()


def test_assigns_and_removes_a_repayment(
    window, services, monkeypatch, purchase_and_refund, trip
):
    group, erika = trip
    incoming = purchase_and_refund[Decimal("25.00")].transaction.id
    view = window.transactions_view
    select(view, incoming)
    monkeypatch.setattr(RepaymentDialog, "exec", lambda dialog: dialog.accept() or 1)
    view.actions_button.repay_action.trigger()
    repaid = next(r for r in view.table.rows() if r.id == incoming)
    assert texts_of(repaid)["Art"] == "Rückzahlung"
    assert services.sharing.debts(group.id)[0].repaid == Decimal("25.00")
    select(view, incoming)
    view.actions_button.unrepay_action.trigger()
    assert services.sharing.debts(group.id)[0].repaid == 0


def texts_of(row_):
    return {column.title: column.text(row_) for column in TRANSACTION_COLUMNS}


def test_sharing_without_groups_explains_what_to_do(
    window, services, purchase_and_refund, warnings
):
    view = window.transactions_view
    select(view, purchase_and_refund[Decimal("-800.00")].transaction.id)
    view.actions_button.share_action.trigger()
    assert warnings == ["Lege zuerst unter „Gruppen“ eine Gruppe an."]


def test_manages_groups_and_people(window, services, monkeypatch):
    def enter(name):
        def exec_dialog(dialog):
            dialog.name_edit.setText(name)
            dialog.accept()
            return dialog.result()

        monkeypatch.setattr(NameDialog, "exec", exec_dialog)

    view = window.groups_view
    window.show_view(view)
    assert view.empty_card.isVisible()
    enter("WG")
    view.empty_card.findChild(Button).click()
    enter("Urlaub")
    view.create_button.click()
    assert [view.group_list.item(i).text() for i in range(2)] == ["WG", "Urlaub"]
    view.group_list.setCurrentRow(1)
    enter("Erika")
    view.add_person_button.click()
    assert view.group_list.currentRow() == 1
    assert [debt.person.name for debt in view.debt_table.rows()] == ["Erika"]
    assert view.summary_label.text() == "Niemand schuldet dir etwas."
    view.debt_table.selectRow(0)
    monkeypatch.setattr(DeleteDialog, "confirmed", lambda dialog: True)
    view.delete_person_button.click()
    assert view.debt_table.rows() == []
    view.delete_group_button.click()
    assert view.group_list.count() == 1


def test_checks_of_a_table_survive_new_rows_and_sorting(qapp):
    columns = (Column("Name", lambda name: name, 100),)
    table = RowTable(columns, row_id=lambda name: name, checkable=True)
    table.set_rows(["b", "a", "c"])
    table.toggle(1)
    table.set_rows(["c", "a"])
    table.enable_sorting()
    assert table.rows() == ["c", "a"]
    table.sortByColumn(0, Qt.SortOrder.AscendingOrder)
    assert table.rows() == ["a", "c"]
    assert table.checked_ids() == {"a"}
    assert table.model().index(0, 0).data(Qt.ItemDataRole.CheckStateRole) == (
        Qt.CheckState.Checked
    )


def test_part_lists_its_transactions_and_can_change_their_category(
    window, services, purchase_and_refund
):
    refund = purchase_and_refund[Decimal("25.00")].transaction.id
    purchase = purchase_and_refund[Decimal("-60.00")].transaction.id
    services.refunds.link(refund, {purchase: Decimal("25.00")})
    categories = {c.name: c.id for c in services.categories.categories()}
    window.accounts_view.data_changed.emit()
    view = window.analysis_view.spending
    window.show_view(window.analysis_view)
    view.period_switcher.moved.emit(-1)  # July, the month of the purchase
    view.select(categories["Konsum"])
    assert view.transactions_card.isHidden()

    # Clicking the part shows the purchase and the refund that count in it.
    view.detail_table.clicked.emit(view.detail_table.model().index(0, 0))
    table = view.transactions_table
    assert not view.transactions_card.isHidden()
    assert view.transactions_title.text().startswith("Konsum im Zeitraum Juli 2025")
    assert {row_.id for row_ in table.rows()} == {purchase, refund}
    assert not view.linked_hint.isHidden()

    # A refund takes the category of its purchase.
    position = [row_.id for row_ in table.rows()].index(refund)
    table.selectRow(position)
    assert not table.category_button.isEnabled()

    # Clicking the part again hides the transactions.
    view.detail_table.clicked.emit(view.detail_table.model().index(0, 0))
    assert view.transactions_card.isHidden()
    view.detail_table.clicked.emit(view.detail_table.model().index(0, 0))

    # The purchase moves to another category, and its refund with it.
    table.selectRow([row_.id for row_ in table.rows()].index(purchase))
    table.category_button.category_chosen.emit(categories["Wohnen"])
    assert view.detail_card.isHidden()
    assert view.transactions_card.isHidden()
    view.select(categories["Wohnen"])
    view.detail_table.clicked.emit(view.detail_table.model().index(0, 0))
    assert {row_.id for row_ in table.rows()} == {purchase, refund}


def test_choosing_another_main_category_hides_the_transactions(
    window, services, purchase_and_refund
):
    categories = {c.name: c.id for c in services.categories.categories()}
    view = window.analysis_view.spending
    window.show_view(window.analysis_view)
    view.select(categories["Wohnen"])
    view.detail_table.clicked.emit(view.detail_table.model().index(0, 0))
    assert not view.transactions_card.isHidden()
    assert view.linked_hint.isHidden()
    view.select(None)
    assert view.transactions_card.isHidden()
    view.select(categories["Wohnen"])
    assert view.transactions_card.isHidden()


def test_group_lists_its_transactions_with_the_actions_of_the_list(
    window, services, purchase_and_refund
):
    purchase = purchase_and_refund[Decimal("-60.00")].transaction.id
    repayment = purchase_and_refund[Decimal("25.00")].transaction.id
    flat = services.sharing.create_group("WG")
    erika = services.sharing.add_person(flat.id, "Erika")
    services.sharing.create_group("Urlaub")
    services.sharing.share(purchase, flat.id, [SELF, erika.id])
    services.sharing.repay(repayment, flat.id, erika.id)
    view = window.groups_view
    window.show_view(view)
    window.accounts_view.data_changed.emit()

    view.group_list.setCurrentRow(0)
    assert view.transactions_title.text() == "Umsätze in „WG“"
    rows = {row_.id: row_ for row_ in view.transaction_table.rows()}
    assert set(rows) == {purchase, repayment}
    assert rows[repayment].entry.kind is EntryKind.REPAYMENT
    assert view.no_transactions_label.isHidden()
    assert [debt.open for debt in view.debt_table.rows()] == [Decimal("5.00")]

    view.group_list.setCurrentRow(1)
    assert view.transaction_table.isHidden()
    assert not view.no_transactions_label.isHidden()

    # Unsharing through the actions of the card removes the purchase and its debt.
    view.group_list.setCurrentRow(0)
    position = [row_.id for row_ in view.transaction_table.rows()].index(purchase)
    view.transaction_table.selectRow(position)
    assert view.actions_button.unshare_action.isEnabled()
    view.actions_button.unshare_action.trigger()
    assert [row_.id for row_ in view.transaction_table.rows()] == [repayment]
    assert [debt.open for debt in view.debt_table.rows()] == [Decimal("-25.00")]


def test_double_click_on_a_part_keeps_its_transactions_open(
    window, services, purchase_and_refund
):
    categories = {c.name: c.id for c in services.categories.categories()}
    view = window.analysis_view.spending
    window.show_view(window.analysis_view)
    view.select(categories["Wohnen"])
    index = view.detail_table.model().index(0, 0)
    view.detail_table.selectRow(0)
    view.detail_table.clicked.emit(index)
    view.detail_table.activated.emit(index)
    assert not view.transactions_card.isHidden()

    # After reloading, the part is still highlighted, so a click hides it.
    view.period_switcher.moved.emit(-1)
    view.period_switcher.moved.emit(1)
    assert [part.name for part in view.detail_table.selected_rows()] == [
        "Ohne Unterkategorie"
    ]
    view.detail_table.clicked.emit(index)
    assert view.transactions_card.isHidden()


def test_failing_transactions_of_a_part_are_reported(
    window, services, purchase_and_refund, monkeypatch
):
    categories = {c.name: c.id for c in services.categories.categories()}
    view = window.analysis_view.spending
    window.show_view(window.analysis_view)
    view.select(categories["Wohnen"])
    view.detail_table.clicked.emit(view.detail_table.model().index(0, 0))

    def fail(*args):
        raise StorageError("Die Datei ist gesperrt.")

    messages = []
    monkeypatch.setattr(services.analysis, "contributions", fail)
    monkeypatch.setattr(
        QMessageBox, "warning", lambda parent, title, text, *args: messages.append(text)
    )
    view.select(categories["Wohnen"])
    assert messages == ["Die Datei ist gesperrt."]


def test_fitted_table_leaves_room_for_both_scroll_bars(qapp):
    columns = tuple(Column(f"Spalte {i}", str, 100) for i in range(5))
    table = RowTable(columns)
    table.resize(520, 300)
    table.set_rows(range(20))
    table.fit_to_rows(max_rows=5)
    header = table.horizontalHeader().sizeHint().height()
    rows = 5 * table.verticalHeader().defaultSectionSize()
    # 500 px of columns fit into 518 px, but not beside the vertical scroll bar.
    bar = table.horizontalScrollBar().sizeHint().height()
    assert table.height() == header + rows + 2 + bar


def test_income_tab_shows_income_per_category_reduced_by_deductions(
    window, services, import_file, purchase_and_refund
):
    import_file(
        HEADER
        + row("02.08.2025", amount="2500,00")
        + row("20.08.2025", amount="-100,00")
    ).accept()
    entries = {e.transaction.details.amount: e for e in services.ledger.entries()}
    salary = entries[Decimal("2500.00")].transaction.id
    payback = entries[Decimal("-100.00")].transaction.id
    categories = {c.name: c.id for c in services.categories.categories()}
    services.categorization.set_category({salary}, categories["Einkommen"])
    services.deductions.link(payback, {salary: Decimal("100.00")})
    window.accounts_view.data_changed.emit()

    view = window.analysis_view
    window.show_view(view)
    view.tabs.setCurrentWidget(view.income)
    assert view.period_controls.currentWidget() is view.income.period_controls
    income = view.income
    assert income.period == Period(2025, 8)
    assert income.chart_card.findChild(QLabel).text() == "Einnahmen nach Kategorie"
    shares = create_overview(income._totals).shares
    assert [(s.name, s.amount) for s in shares] == [
        ("Einkommen", Decimal("2400.00")),
        ("Nicht zugeordnet", Decimal("25.00")),
    ]

    # The salary part lists the salary and the deduction that reduces it.
    income.select(categories["Einkommen"], categories["Einkommen"])
    rows = {row_.id for row_ in income.transactions_table.rows()}
    assert rows == {salary, payback}
    assert not income.linked_hint.isHidden()

    # Each tab keeps its own period.
    income.period_switcher.moved.emit(-1)
    assert income.period == Period(2025, 7)
    assert view.spending.period == Period(2025, 8)


def test_analysis_switches_to_quarters_and_back_to_the_month(
    window, purchase_and_refund
):
    window.show_view(window.analysis_view)
    view = window.analysis_view.spending
    view.unit_control._group.button(1).click()
    assert view.period == Period(2025, quarter=3)
    assert view.period_switcher._text.text() == "3. Quartal 2025"
    # July and August, with the purchase and the rent.
    assert {s.name for s in create_overview(view._totals).shares} == {
        "Konsum",
        "Wohnen",
    }
    view.period_switcher.moved.emit(-1)
    assert view.period == Period(2025, quarter=2)
    view.period_switcher.moved.emit(1)
    view.unit_control._group.button(0).click()
    assert view.period == Period(2025, 8)


def test_analysis_keeps_the_unit_when_the_first_data_arrives(
    window, services, import_file
):
    window.show_view(window.analysis_view)
    view = window.analysis_view.spending
    view.unit_control._group.button(1).click()
    services.accounts.create("Girokonto")
    import_file(HEADER + row("15.03.2021")).accept()
    window.accounts_view.data_changed.emit()
    assert view.period == Period(2021, quarter=1)


def test_settlement_date_moves_rent_to_the_next_month(
    window, services, monkeypatch, purchase_and_refund
):
    """The rent of 01.08.2025 counts for July, as if paid in advance."""

    def exec_dialog(dialog):
        assert dialog.date_edit.date().toPython() == date(2025, 8, 1)
        dialog.date_edit.setDate(date(2025, 7, 31))
        dialog.accept()
        return dialog.result()

    monkeypatch.setattr(SettlementDialog, "exec", exec_dialog)
    view = window.transactions_view
    rent = [r.details.amount for r in view.table.rows()].index(Decimal("-800.00"))
    view.table.selectRow(rent)
    actions = view.actions_button
    assert actions.settle_action.isEnabled()
    assert not actions.unsettle_action.isEnabled()
    actions.settle_action.trigger()
    (row_,) = view.table.selected_rows()
    assert row_.entry.count_date == date(2025, 7, 31)
    assert texts_of(row_)["Verrechnungsdatum"] == "31.07.2025"

    window.show_view(window.analysis_view)
    analysis = window.analysis_view.spending
    assert "Wohnen" not in {s.name for s in create_overview(analysis._totals).shares}

    window.show_view(view)
    view.table.selectRow([r.id for r in view.table.rows()].index(row_.id))
    assert actions.unsettle_action.isEnabled()
    actions.unsettle_action.trigger()
    assert view.table.selected_rows()[0].entry.settlement_date is None


def test_analysis_offers_the_actions_of_the_transaction_list(
    window, services, purchase_and_refund
):
    rent = purchase_and_refund[Decimal("-800.00")].transaction.id
    home = next(c.id for c in services.categories.categories() if c.name == "Wohnen")
    window.show_view(window.analysis_view)
    view = window.analysis_view.spending
    view.select(home, home)
    table = view.transactions_table
    actions = view.actions_button
    assert not actions.isEnabled()
    table.selectRow([row_.id for row_ in table.rows()].index(rent))
    assert actions.settle_action.isEnabled()
    assert actions.share_action.isEnabled()

    # Marked as transfer, the rent no longer counts as spending.
    actions.mark_action.trigger()
    assert services.ledger.entry(rent).kind is EntryKind.TRANSFER
    assert home not in {s.key for s in create_overview(view._totals).shares}

    window.show_view(window.analysis_view)
    window.analysis_view.tabs.setCurrentWidget(window.analysis_view.income)
    assert window.analysis_view.income.actions_button is not actions
