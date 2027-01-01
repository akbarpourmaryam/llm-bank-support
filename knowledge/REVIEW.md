# Chase source review

Reviewed January 1, 2027 for the US personal banking demo. Snapshot `d239fc1e9d1e4791` contains 133 passages from 29 public web pages and two disclosures. It covers selected customer service questions. Individual account terms and future changes may differ.

## Coverage

| Category | Passages |
| --- | ---: |
| `account-management` | 12 |
| `checking` | 18 |
| `credit-cards` | 10 |
| `debit-cards` | 13 |
| `disputes-refunds` | 16 |
| `fees-interest` | 14 |
| `fraud-security` | 13 |
| `payments` | 11 |
| `savings` | 11 |
| `transfers` | 15 |

## How to check a passage

Find its ID in [chase.json](chase.json). The parent record links to the official Chase source. Each passage has a section description to help locate the evidence. For PDFs, use the printed page number and compare the document's effective date. Product and category are different fields. For example, a savings account ATM withdrawal can be a fee question.

The review compared the notes with the linked sources, including conditions such as transaction status, channel, product and time zone. The offline tests check data structure and consistency. They cannot tell whether a policy has changed since this review.

### Decisions that affect retrieval

- **Disputes and suspected fraud.** Compare [the dispute guide](https://www.chase.com/personal/credit-cards/dispute) with [fraud reporting](https://www.chase.com/digital/resources/privacy-security/security/report-fraud). Posting requirements for recognized charge errors must never delay a report of suspected unauthorized activity.
- **Product fees.** The [fee disclosure](https://www.chase.com/content/dam/chase-ux/documents/personal/checking/ABSF-en.pdf) covers Total Checking on page 3 and Savings and Premier Savings on pages 8–9. The monthly fee footnote on page 15 describes the initial exemption for new and converted accounts. The related passage IDs connect these conditions.
- **Timing.** Direct [card payments](https://www.chase.com/personal/credit-cards/login-epay) and [Online Bill Pay](https://www.chase.com/digital/online-bill-pay) use different schedules. A payment's credit date can differ from the date it appears in account activity.
- **General education.** Four credit education articles explain common practices. Their product field is `General credit card education`. They cannot establish a given customer's APR, rewards entitlement, refund date or individual card controls.

### Using this snapshot

Run `python3 knowledge/prepare.py` from the repository root. Use just the file printed by that command. Older builds contain overlapping records. For future retrieval, include the product and passage text in the search input, retain the ID and source metadata for citations, and inspect relevant `related_ids` for exceptions. An empty list is valid. The live app does not use these records yet.

Before adopting a new release, revisit the source URLs, especially monetary thresholds and deadlines. Preserve stable IDs when updating a rule. Mark an unresolved source `reference_only` with an empty passage list and review any links to withdrawn passages. Rebuild, run the tests and record the new revision.

## Source index

The section labels in the catalog are editorial descriptions. Website text and PDF files are not archived in the project.

### Cards, disputes and refunds

| Source ID | Official Chase reference | Passages |
| --- | --- | ---: |
| `card` | [Adding authorized users](https://www.chase.com/personal/credit-cards/add-authorized-user) | 1 |
| `credituser` | [Authorized user responsibilities](https://www.chase.com/personal/credit-cards/education/basics/what-is-an-authorized-user-on-a-credit-card) | 4 |
| `lock` | [Mobile credit card controls](https://www.chase.com/digital/customer-service/helpful-tips/credit-cards/mobile/lock-unlock-card) | 1 |
| `cardlock` | [Replacing and renewing cards](https://www.chase.com/digital/replace-card) | 5 |
| `debit` | [Debit and ATM card services](https://www.chase.com/personal/personal-account/faqs/debit-atm-card) | 3 |
| `dispute` | [Card disputes](https://www.chase.com/personal/credit-cards/dispute) | 12 |
| `refund` | [Card refunds and rewards](https://www.chase.com/personal/credit-cards/education/basics/how-refunds-and-returns-work-on-credit-cards) | 5 |

### Payments and transfers

| Source ID | Official Chase reference | Passages |
| --- | --- | ---: |
| `pay` | [Credit card payments](https://www.chase.com/personal/credit-cards/login-epay) | 3 |
| `autopay` | [Automatic payments in the mobile app](https://www.chase.com/digital/customer-service/helpful-tips/credit-cards/mobile/set-up-autopay) | 1 |
| `paymentchange` | [Editing automatic card payments](https://www.chase.com/digital/customer-service/helpful-tips/credit-cards/mobile/change-autopay) | 1 |
| `bill` | [Online Bill Pay and electronic bills](https://www.chase.com/digital/online-bill-pay) | 6 |
| `transfers` | [Transfers between Chase and other banks](https://www.chase.com/digital/transfer) | 5 |
| `wire` | [Personal wire transfers](https://www.chase.com/digital/wire-transfer/faqs) | 11 |

### Accounts, deposits, fees and interest

| Source ID | Official Chase reference | Passages |
| --- | --- | ---: |
| `checking` | [Total Checking account features](https://www.chase.com/personal/checking/total-checking) | 3 |
| `savings` | [Savings account fees](https://www.chase.com/personal/fees/savings) | 5 |
| `sav` | [Premier Savings account charges](https://www.chase.com/personal/fees/premier-savings) | 3 |
| `direct` | [Direct deposit setup](https://www.chase.com/digital/direct-deposit) | 2 |
| `mobile` | [Mobile check deposits](https://www.chase.com/digital/mobile-deposits) | 3 |
| `atm` | [Chase ATMs and cardless access](https://www.chase.com/digital/atms) | 7 |
| `atmdebit` | [Debit Card Coverage and exceptions](https://www.chase.com/personal/checking/overdraft-services/debit-card-coverage) | 4 |
| `overdraft` | [Overdrafts and backup accounts](https://www.chase.com/personal/checking/overdraft-services/faqs) | 5 |
| `apr` | [Finding a credit card APR](https://www.chase.com/personal/credit-cards/education/interest-apr/how-to-check-interest-rate-on-apr) | 3 |
| `accrue` | [Interest on carried balances](https://www.chase.com/personal/credit-cards/education/interest-apr/when-does-interest-start-to-accrue-on-credit-card) | 4 |
| `agreement` | [Deposit account agreement](https://www.chase.com/content/dam/chase-ux/documents/personal/checking/deposit-account-agreement.pdf) · effective 2026-11-15 | 4 |
| `fees` | [Additional banking services and fees](https://www.chase.com/content/dam/chase-ux/documents/personal/checking/ABSF-en.pdf) · effective 2026-11-15 | 10 |

### Security and account management

| Source ID | Official Chase reference | Passages |
| --- | --- | ---: |
| `safety` | [Identifying suspicious email](https://www.chase.com/digital/resources/privacy-security/security/suspicious-emails) | 2 |
| `security` | [Account security and scam prevention](https://www.chase.com/digital/resources/privacy-security/security/how-you-can-protect) | 9 |
| `report` | [Reporting suspected fraud](https://www.chase.com/digital/resources/privacy-security/security/report-fraud) | 1 |
| `alert` | [Choosing and managing account alerts](https://www.chase.com/personal/mobile-online-banking/login-alerts) | 4 |
| `stmt` | [Paperless statements and documents](https://www.chase.com/personal/mobile-online-banking/login-paperless) | 5 |
| `update` | [Contact information](https://www.chase.com/personal/credit-cards/update-account) | 1 |
