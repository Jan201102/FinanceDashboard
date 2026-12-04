"""Runs the main window on real CSV files in a temporary folder."""

import time

import pytest
from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import QCheckBox, QMessageBox
from test_gls_bank import HEADER, row
from test_gls_bank_2021 import HEADER as HEADER_2021
from test_gls_bank_2021 import row as row_2021

from finance_dashboard.composition import create_repositories, create_services
from finance_dashboard.frontend.account_dialog import AccountDialog
from finance_dashboard.frontend.import_dialog import ImportDialog
from finance_dashboard.frontend.main_window import MainWindow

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
    assert dialog.summary_label.text().startswith("Neu: 2 Umsätze.")
    assert not dialog.balance_group.isVisible()
    dialog.accept()
    assert not dialog.isVisible()

    window.accounts_view.data_changed.emit()
    assert len(window.transactions_view.table.rows()) == 2
    window.tabs.setCurrentWidget(window.accounts_view)
    (summary,) = window.accounts_view.table.rows()
    assert (summary.account.iban, summary.transaction_count) == ("DE00OWN", 2)

    assert "Bereits vorhanden: 2" in import_file(text).summary_label.text()


def test_invalid_file_shows_problems_and_cannot_be_imported(services, import_file):
    services.accounts.create("Girokonto")
    dialog = import_file(HEADER + row() + row(currency="USD"))
    assert [problem.line for problem in dialog.problem_table.rows()] == [3]
    assert dialog.problem_table.isVisible()
    assert not dialog.preview_table.isVisible()
    assert not dialog.import_button.isEnabled()


def test_asks_for_missing_balance(services, import_file):
    services.accounts.create("Girokonto")
    dialog = import_file(HEADER_2021 + row_2021(), "GLS Bank (Umsatzanzeige, 2021)")
    assert dialog.balance_group.isVisible()
    assert not dialog.import_button.isEnabled()
    dialog.amount_edit.setText("1.000,00")
    assert dialog.import_button.isEnabled()
    dialog.accept()
    (summary,) = services.accounts.summaries()
    assert summary.balance.amount == 1000


def test_corrects_transfer_and_keeps_selection(window, services, import_file):
    services.accounts.create("Girokonto")
    import_file(HEADER + row() + row("28.08.2025")).accept()
    view = window.transactions_view
    view.data_changed.emit()
    view.table.selectRow(1)
    assert view.mark_button.isEnabled() and not view.unmark_button.isEnabled()
    view.mark_button.click()
    assert [row.is_transfer for row in view.table.rows()] == [False, True]
    assert [row.is_transfer for row in view.table.selected_rows()] == [True]
    assert view.unmark_button.isEnabled() and not view.mark_button.isEnabled()


def test_selection_follows_sorting(window, services, import_file):
    services.accounts.create("Girokonto")
    import_file(HEADER + row() + row("28.08.2025", amount="-99,00")).accept()
    view = window.transactions_view
    view.data_changed.emit()
    view.table.selectRow(0)
    (selected,) = view.table.selected_rows()
    view.table.sortByColumn(5, Qt.SortOrder.AscendingOrder)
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
    assert warnings == ["Bitte legen Sie zuerst ein Konto an."]
    assert window.tabs.currentWidget() is window.accounts_view


def test_creates_and_renames_account(window, monkeypatch, warnings):
    def enter(name):
        def exec_dialog(dialog):
            dialog.name_edit.setText(name)
            dialog.accept()
            return dialog.result()

        monkeypatch.setattr(AccountDialog, "exec", exec_dialog)

    view = window.accounts_view
    window.tabs.setCurrentWidget(view)
    enter(" ")
    view.create_button.click()
    assert len(warnings) == 1 and view.table.rows() == []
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
    buttons = QMessageBox.StandardButton
    answer = buttons.Yes if is_confirmed else buttons.No
    monkeypatch.setattr(QMessageBox, "question", lambda *args: answer)
    services.accounts.create("Girokonto")
    window.tabs.setCurrentWidget(window.accounts_view)
    window.accounts_view.table.selectRow(0)
    window.accounts_view.delete_button.click()
    assert len(services.accounts.accounts()) == (0 if is_confirmed else 1)


def test_damaged_file_is_shown_and_not_overwritten(qapp, services, tmp_path):
    path = tmp_path / "data" / "accounts.csv"
    path.parent.mkdir()
    path.write_text("kaputt")
    window = MainWindow(services)
    window.show()
    assert "accounts.csv" in window.error_label.text()
    assert path.read_text() == "kaputt"

    path.unlink()
    window.accounts_view.data_changed.emit()
    assert not window.error_label.isVisible()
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
    window.tabs.setCurrentWidget(window.accounts_view)
    window.accounts_view.table.doubleClicked.emit(
        window.accounts_view.table.model().index(0, 0)
    )


def test_canceled_import_dialog_is_deleted(qapp, window, services, monkeypatch):
    services.accounts.create("Girokonto")
    monkeypatch.setattr(ImportDialog, "exec", lambda dialog: 0)
    window.transactions_view.import_button.click()
    qapp.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert window.findChildren(ImportDialog) == []
