# Live relay verification

`github-live-delivery.json` records a real PR #12 synchronization from GitHub
through HMAC-validated Azure Function intake, managed-identity Event Hubs,
Eventstream and `BrainEntityLatest()`. The observed source-to-query upper bound
was 11.954 seconds. A requested GitHub redelivery produced two raw copies of one
event ID and one latest entity. Source events are correctly `simulation=false`.

The relay returned HTTP 401 for an unsigned GitHub request, health returned 200,
and all nine Functions were indexed. The exact repository webhook is active for
push, pull_request and issues. The signing secret is in Key Vault and never
included in these artifacts. Source adapters with absent configuration remain
disabled or reject requests; SharePoint file copying additionally refuses
activation until destination access enforcement is implemented.

Initial code upload failed with `BlobUploadFailedException` / Storage 403.
Storage diagnostics identified OAuth authentication using the expected relay
identity with `AuthorizationFailure`. After private endpoints/DNS/roles were
verified and the new relay Function restarted, the package deployed successfully.
Storage and Key Vault public access stayed disabled throughout the final path.
The original shared Event Hubs namespace also retained local authentication disabled.

The implementation was initially tested in the existing workspace (241 tests).
The focused PR branch, excluding the earlier payments-demo commit, passed the
full suite of 244 tests. Relay-specific checks passed 21 contract tests and 16
runtime tests. Python compilation, Bicep build and Terraform formatting passed.

The deployed code corresponds to the relay sources in the implementation commit;
the focused PR implementation commit is `0e4542c5f85f9736b256befef70f29b8548cd1b0`.
Later evidence/docs commits do not change the running app. Operator read-back is
not proof of second-user authorization, OneLake policy propagation, or an
ontology/Data Agent cutover. The PR remains a draft for boundary review.

`azure-monitor-live-delivery.json` records an actual metric alert raised by
deliberate validation traffic on this relay, delivered through the common-alert
Function receiver to the same backbone. The fired event was verified; the
resolved transition was not observed. The temporary validation rule was disabled
after the test and that state was read back. Selected App Insights telemetry
export is still unfinished, so issue #10 remains open.
