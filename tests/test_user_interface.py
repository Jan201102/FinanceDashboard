"""Runs the main window on real CSV files in a temporary folder."""

import time
from decimal import Decimal

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QCheckBox
from test_gls_bank import HEADER, row
from test_gls_bank_2021 import HEADER as HEADER_2021
from test_gls_bank_2021 import row as row_2021

from finance_dashboard.composition import create_repositories, create_services
from finance_dashboard.frontend.account_dialog import AccountDialog
from finance_dashboard.frontend.design.dialogs import DeleteDialog
from finance_dashboard.frontend.design.theme import ThemeMode, theme
from finance_dashboard.frontend.import_dialog import ImportDialog
from finance_dashboard.frontend.main_window import MainWindow
from finance_dashboard.frontend.name_dialog import NameDialog
from finance_dashboard.frontend.presenters.formatting import parse_amount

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
    view.table.sortByColumn(4, Qt.SortOrder.AscendingOrder)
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
    assert window.pages.currentWidget() is window.accounts_view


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
    view.mark_button.click()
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
