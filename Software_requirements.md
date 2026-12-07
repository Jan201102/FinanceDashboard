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

# new ideas
## usability
- hot key for adding to group
- add transaction menu in group, where multiple transactions can be selected and split simultaneously
- SQL style query to modify multiple transactions at once, e.g. "set category to X where category is Y and amount > 100"
- make entries in "umsätz" copyable, for example the user wants to copy the description of a transaction

- fast action to google a Name, e.g. to find out what a company is, or to find a receipt for a transaction

## logic
- i a group i people pay for me, this will not be in my payments, but i will still have to pay my share. so the app should allow me to add a transaction that is not in my bank data, best would be to add it directly in the group, and it should be marked with a seperate tag like "virtual spending", we need to think about how this will affect my envelopes etc.

- allow basic group analysis like total group spending, and personal share of the group spending.