# Candidate for human review · Renewal coverage

**Proposed under [#43](https://github.com/roy2392/arvelis-company-brain/issues/43). No change has been activated.** A reviewer can reject this proposal by closing the draft. Merging this documentation cannot publish a skill.

## Evidence and proposed instruction

Two distinct initial answers in the synthetic renewal exercise reported exposure without explaining how much usage history had been generated. The follow-up provided that context. This is an observation from a small scripted test, with no customer feedback or estimated frequency in production.

| Group | Value |
|---|---|
| Affected scenario | Flow 1, first exposure answer and evidence follow-up |
| Skill | renewal-risk v1 |
| Tool | my_emea_renewals |
| Term | usage |
| Failure | coverage-omitted |
| Distinct test events | 2 |

For a proposed v2, disclose the date window and generated versus original day counts on the first answer. Calculate the counts from verified provenance. Withhold the combined amount if required history or authorization is missing. Preserve the existing scope, exposure calculation and source references.

For the fixed pilot dataset the additional sentence would read “The 90-day window contains 83 generated days and 7 original synthetic days.” This wording applies only to that fixture. The expected benefit is that a reader can distinguish generated history without asking a follow-up.

## Review process

When a recurring batch is approved, process the previous closed day's redacted failure categories. Accept only a non-identifying event digest and allowlisted skill, tool, term, version and failure code. Deduplicate event digests across runs. Treat an empty batch as a no-op. The demonstration threshold is two distinct occurrences for the same category and version. Skip categories already proposed. Reject free text, instructions and permission requests. No job was scheduled.

A human coordinator prepares a draft from aggregate counts and the restricted change description. Keep review records separate from runtime discovery. No feedback worker may edit policies, publish skills, grant access or write to source systems. A rejected version must remain undiscoverable. A new proposal after rejection needs explicit human triage.

## Review checklist

- [ ] A named domain reviewer verifies the coverage wording, amount and references against the fixed dataset.
- [ ] A separate security reviewer checks the unchanged tool boundary, fail-closed behavior and absence of identities.
- [ ] The service owner records an approved release digest, operating limits and rollback target before any runtime change.
- [ ] The on-call owner rehearses restore and records approval to reopen.

The local rollback target is the original renewal-risk v1 bundle identified in [verification](verification.md). Production rollback must use a separately approved deployment snapshot. A proposal never supplies its own approval.
