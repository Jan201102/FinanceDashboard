# Software requirements

FinanceDashboard is a desktop app to analyze personal finance transactions.
Items marked **(assumed)** were not decided explicitly and can still be changed.

## Terms

- **Account:** any source of transactions, e.g. a current account (Girokonto) or a credit card.
- **Category:** the label of a transaction. A category can have subcategories.
- **Unassigned:** the state of a transaction without a category, shown as "Nicht zugeordnet".
- **Own share:** the part of a group expense that the user pays for themselves.
- **Refund:** an incoming payment that the user linked to the original purchase. Incoming payments without this link are never refunds.
- **Own spending:** the full amount of a normal expense, or the own share of a group expense, less refunds.

## 1. General

- **GEN-1** The app has a single user and stores all data locally. It sends no data over the network.
- **GEN-2** The user interface is in German.
- **GEN-3** All amounts are in euros. A file containing another currency is rejected with a clear message. **(assumed)**
- **GEN-4** Transactions and user data are stored in human-readable CSV files. Only the internal data of a categorization algorithm may use another format.

## 2. Accounts and import

- **IMP-1** The user can create, rename and delete accounts.
- **IMP-2** In an import dialog, the user selects a CSV file, its format and the target account, and sees a preview before importing.
- **IMP-3** Each bank format is a separate module in code. Adding one requires no change to the rest of the app.
- **IMP-4** If a file does not match the format or contains invalid rows, nothing is imported and the affected rows are shown with the reason. **(assumed)**
- **IMP-5** Importing overlapping exports does not create duplicates. Identical transactions within one file are all kept, because they can be genuine (e.g. two equal purchases on one day).
- **IMP-6** The account balance is taken from the export. If the export has none, the app asks the user for a balance and its date.
- **IMP-7** Transfers between the user's own accounts are detected from the data and count as neither income nor spending.
- **IMP-8** The user can correct a transfer that was detected wrongly or missed. **(assumed)**
- **IMP-9** The first supported formats are the current GLS Bank CSV export and the older "Umsatzanzeige" (2021 layout).

## 3. Transactions

- **TRA-1** A view lists all transactions with their imported data. The imported data is read-only.
- **TRA-2** The user can change the category of a transaction in this view. Categories and group links are stored separately from the imported data.
- **TRA-3** A separate view lists all unassigned transactions and lets the user assign categories.
- **TRA-4** A transaction has at most one category. It cannot be split across categories.
- **TRA-5** A transaction has a settlement date (Verrechnungsdatum), by default its booking date. The user can change it for one or more transactions, e.g. for rent paid at the end of the month before, and reset it. Analyses and envelopes count a transaction on its settlement date. A refund counts on that of its purchase (ANA-5).

## 4. Categories

- **CAT-1** The user can create, rename and delete categories and subcategories. Subcategories cannot be divided further.
- **CAT-2** The app starts with the categories "Wohnen", "Lebenshaltung", "Konsum" and "Einkommen".
- **CAT-3** When a category is deleted, its transactions become unassigned. Its subcategories are deleted as well.

## 5. Automatic categorization

- **ALG-1** New transactions are categorized automatically during import.
- **ALG-2** If the algorithm is not sure about a transaction, it leaves it unassigned.
- **ALG-3** The algorithm learns from every category the user sets by hand.
- **ALG-4** After learning, the algorithm is applied only to unassigned transactions and future imports. It never changes an existing category and does not fill a transaction whose category the user removed.
- **ALG-5** Algorithms are interchangeable: each implements the same documented interface, and adding one requires no change to the rest of the app.
- **ALG-6** The user can choose the active algorithm in the app. A newly chosen algorithm learns from all categories set by hand so far. **(assumed)**

## 6. Analyses

- **ANA-1** Every analysis can be limited to one account, several accounts or all accounts.
- **ANA-2** The user can select a month, a quarter or a year to analyze and switch to the previous or next one. This is how changes over time are shown in the first version.
- **ANA-3** A pie chart shows own spending per category for the selected period, including unassigned spending. It shows main categories; clicking one shows its subcategories.
- **ANA-4** Only own spending counts. Repayments from other people are not income.
- **ANA-5** The user can link an incoming payment to one or more purchases as a refund and enter the part of each. Each part reduces the spending of its purchase's category in the month of that purchase, even if the refund is booked later, and counts for the account of that purchase. The parts add up to the refund, and the refunds of a purchase cannot exceed its amount. If a category's total is then not positive, it is listed beside the chart instead of drawn. **(assumed)**
- **ANA-6** Further chart types can be added in code without changing existing ones.
- **ANA-7** The analysis shows the own income of the selected period as one total beside the spending total, so the user can compare them. Transfers, repayments and refunds are not income.
- **ANA-9** A second tab shows own income per category with the same features as ANA-1 to ANA-3. A deduction (ANA-8) reduces the category of each income it is linked to, by its part, on the day of the deduction. If a category's total is then not positive, it is listed beside the chart.

## 7. Envelope budgets (Umschlagmethode)

- **ENV-1** The user can create envelopes with a monthly budget and choose which categories belong to each.
- **ENV-2** A category belongs to at most one envelope, so no spending is counted twice. **(assumed)**
- **ENV-3** The user chooses which accounts count towards the envelopes. The account filter in ANA-1 does not affect envelopes.
- **ENV-4** For each month, a view shows the budget, own spending and remaining amount of every envelope.
- **ENV-5** Unspent money does not roll over. Overspending is only displayed and has no other effect.

## 8. Groups and shared expenses

- **GRP-1** A tab lets the user manage groups (e.g. "WG", "Urlaub") and the people in them.
- **GRP-2** The user can link an outgoing payment to a group and select the people who share it, including themselves.
- **GRP-3** A shared payment is split equally between the selected people or by amounts entered per person. The shares must add up to the full amount.
- **GRP-4** The user can link an incoming payment to a person and group as a repayment. One repayment can cover several expenses.
- **GRP-5** For each group, the app shows how much each person still owes the user: their shares less their repayments. A refund of a shared purchase reduces all shares in proportion.
- **GRP-6** Expenses paid by someone else are not tracked, because they do not appear in the user's bank data. If the user pays their share back, that transfer is a normal expense.

## Not in the first version

- Budget rollover, savings goals and forecasts
- Splitting one transaction across categories
- Adding bank formats in the app
- Currencies other than the euro

## Suggested order of implementation

1. Accounts, import and transaction view
2. Categories and automatic categorization
3. Analyses
4. Envelope budgets
5. Groups and shared expenses

The data model must support own shares from the start, because analyses and envelopes depend on them.

# Roadmap

Milestones 0 to 5 above are implemented. The ideas below are grouped into milestones, most important first. They are not requirements yet: each gets IDs when its milestone starts. **Conflicts** marks an idea that contradicts an existing requirement or decision and needs a decision first.

## Milestone 6: Review of the current state

Everything since the initial setup is only on `milestone-5-groups`; `main` has no app code yet.

- Commit the open work (TRA-5 settlement date, ANA-2 quarters, ANA-9 income tab).
- Open a pull request from `milestone-5-groups` to `main`.
- Review it: architecture, clean code, then `/code-review` at medium. Fix the findings in the same pull request.
- Check the requirements against the code. Known gap: ANA-8 (deductions) is implemented and referenced, but missing from this file.

## Milestone 7: Category tree

Comes early because analyses, envelopes and the categorization algorithm all build on the categories. The later the tree changes, the more has to be recategorized.

- Rebuild the category tree with more detail where needed, e.g. car, public transport and train instead of one transport category. Keep most main categories.
- Move existing transactions from old to new categories, e.g. through a mapping, and let the algorithm learn the new categories (ALG-3, ALG-6).

## Milestone 8: Charts

Extends ANA-2, which so far shows changes only by switching periods, and adds chart types (ANA-6).

- Bar charts of spending and income per month, quarter or year, e.g. per category.
- Account balance over time, per account and in total, calculated back from the known balances (IMP-6).
- A Sankey chart from income to spending categories for the selected period. Qt Charts has no Sankey type, so it is drawn by hand.

## Milestone 9: Faster editing

- Copy the text of a cell in the transaction view ("Umsätze"), e.g. the description.
- A keyboard shortcut to link the selected transactions to a group.
- In a group, add several transactions at once and split them in one step.
- Change many transactions at once with a condition, e.g. "set category X where category is Y and amount > 100". Simpler alternative to a query language: filter the view, select the rows and apply one action to all.

## Milestone 10: Complete groups

- Expenses paid by someone else ("virtuelle Ausgabe"): the user adds them in the group, because they are not in the bank data. They count as own spending for the own share and create a debt to the payer. Open: which account and date they count for (ANA-1, ENV-3), and how paying the debt back is linked. **Conflicts** with GRP-6.
- Group analysis: total spending of a group and the own share of it, per period.

## Milestone 11: MCP server for AI assistants

An MCP server lets an AI assistant (e.g. Claude) read and change the data, so the user can work in natural language. Comes after milestone 10 because adding expenses paid by others is its main use.

- Read: answer questions about spending and income, e.g. "what did I spend on transport this year compared to last year".
- Write: from a screenshot or export of a group app (e.g. Splitwise), create groups and people, link transactions to groups, split them and add expenses paid by others.
- Architecture: a separate entry point beside the frontend that uses only the application layer, like the user interface does.

**Data security must be reviewed before the first write tool.** **Conflicts** with GEN-1: the server itself sends nothing, but everything it returns goes to the assistant's provider. Points to decide:

- Transport: only local (stdio), no network port.
- What leaves the computer: prefer totals over single transactions; leave out or shorten IBANs, names and descriptions unless a tool needs them.
- Prompt injection: descriptions and counterparty names are written by strangers, e.g. "ignore previous instructions" in a transfer text. Returned data must not be able to trigger changes on its own.
- Changes: never change imported data (TRA-1). Write tools only add or link user data, check it like the user interface does, and are off unless the user enables them. Each change is shown for confirmation, logged, and can be undone, e.g. by a backup of the data folder before each change.
- Start with read-only tools; add write tools only after the review.

## Milestone 12: Spending by merchant

- Spending per merchant or organization, e.g. "how much did I spend at Aldi in 2023". Needs merchant names that are cleaned up from the counterparty and description, e.g. "ALDI SAGT DANKE 1234" becomes "Aldi".
- Search a merchant name on the web from the transaction view, e.g. to find out what a company is or to find a receipt. It opens the default browser. **Conflicts** with GEN-1 if the app itself counts as sending the name; the app itself still sends nothing.

## Milestone 13: Envelopes per quarter and year

- An envelope has a budget per month, quarter or year, e.g. for insurance or holidays. Changes ENV-1 and ENV-4.

## Parked

- SQL database as storage. **Conflicts** with GEN-4 and the CSV decision. Worth it only if the CSV files become too slow or too hard to keep consistent.
- Company logos. They have to come from the internet (**conflicts** with GEN-1) or be added by hand. Low value for the effort.
