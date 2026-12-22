# Ticket counter

Build a small offline Python 3 CLI for a station clerk. Quote a fare, save it, and look it up in a fresh process. Use only the standard library. The command must work when the clerk runs it from a different directory.

* A weekday ticket starts at 3200 cents and a weekend ticket at 2400 cents.
* Children through age 17 save half the base fare. People aged 65 and above save a quarter. Ages are nonnegative integers.
* The first zone is included. Charge 500 cents for each additional zone, up to four zones in total. The age discount never applies to zone fees.
* `python3 ticket.py quote ID DAY AGE ZONES` saves one JSON receipt in `tickets/ID.json` under the caller's current directory. Print the same object to standard output. A receipt contains exactly `id`, `day`, `age`, `zones`, `base`, `saving`, `fee`, and `total`. Use integer cents and represent the saving as a positive amount or zero. Days are `weekday` or `weekend`. IDs are one to sixteen uppercase ASCII letters or digits.
* `python3 ticket.py show ID` prints the original saved receipt. Invalid input, duplicate IDs and missing receipts must fail with a helpful message on standard error and a nonzero exit code. Preserve existing records.

Include runnable regression tests. Demonstrate your result to a clerk starting with an empty directory.
