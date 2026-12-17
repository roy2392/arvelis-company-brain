# Refunds API · Checkout 4.2

Synthetic service for the Caldova SDLC pilot. All records are in memory. No gateway, customer information or real payments are involved.

## Release blocker

A lost response can cause a completed refund to be retried. A second submission of the same refund request must return the original receipt. Two distinct partial refunds on the same order must still work.

## Reproduce

Run `python3 -m unittest -v` from this directory. The regression branch adds a test before applying the fix. A passing local test does not indicate production approval.

## Contract

The checkout client keeps one request ID per refund action and reuses it on retry. The API binds that ID to an order and amount. Reusing an ID with different inputs must fail.
