# Checkout web · Release 4.2

Synthetic checkout client for the Caldova SDLC pilot. There is no external payment connection.

## Scenario

A shopper submits a refund. The API records it, but its response is lost. Checkout retries with the original request ID. The customer must see one receipt and a single refund.

## Release checks

- Retry the same action after a simulated timeout.
- Verify that both requests carry the same ID.
- Confirm one ledger entry in the refunds service.
- Obtain product acceptance of the end-to-end retry before rollout.

Run `node --test` to check the client. The API regression and its proposed fix live in the separate refunds-api repository.
