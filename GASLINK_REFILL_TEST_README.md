# GasLink AI — Isolated Refill Prediction Validation

This is a **read-only / isolated test package**. It does not overwrite Django modules, change a real order's status, or create PostgreSQL test databases.

## Install

In VS Code Terminal on the Mac:

```bash
cd ~/lpg_fyp/lpg_system
source ../venv/bin/activate
unzip -n ~/Downloads/gaslink_refill_validation_20261111.zip -d .
```

## Test A: Actual refill engine with simulated orders

```bash
python manage.py shell -c 'exec(open("gaslink_refill_validation_20261111.py", encoding="utf-8").read())'
```

Expected: `PASS: 10/10 refill prediction checks`. These scenarios exercise the **real installed `recommendations.refill_engine.build_refill_prediction` implementation** but mock database managers, so no live PostgreSQL data is touched.

If you see a failed assertion or an import error, share the output. Do not replace `refill_engine.py` blindly.

## Test B: Inspect real historical orders for Peter_08 (read-only)

```bash
python manage.py shell -c 'exec(open("gaslink_refill_history_audit_20261111.py", encoding="utf-8").read())'
```

This only reads delivered orders and delivery history; it does not create recommendations or modify dates. It tells you whether there are at least two distinct dated delivered events, and whether the engine would need to use a weaker proxy based on placement dates.

To audit a different demo customer, edit only the `username = "Peter_08"` line in the audit script.

## Interpretation

* Three dated deliveries on 1 Sep, 1 Oct, 31 Oct 2026 -> 30 and 30 day gaps -> 30 Nov 2026 estimated next reorder date.
* An account with fewer than two distinct dated events should **not** receive a guessed prediction.
* A date calculated from **order placement dates** is a fallback and is less reliable than recorded delivery status timestamps.
* Refill dates estimate ordering cadence, **not real cylinder gas level**. No IoT hardware is assumed.

## Payment after refill

For the COD payment flow, separately verify `payment_method`, `payment_status`, receipt, and supplier payment confirmation. Keep delivery status separate from payment status; do not treat `DELIVERED` as automatically `PAID` without a collection confirmation.
