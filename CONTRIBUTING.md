# Contributing

Thank you for improving Arvelis Company Brain. Contributions should make the
deployment reproducible, preserve source evidence, and keep business-data
access scoped to the authorized caller.

## Start with a focused change

Open an issue for a substantial behavior change, source integration, or
authentication change. Describe the user problem, expected behavior, and how
to verify it with synthetic data. Small fixes can go directly to a pull
request. Report vulnerabilities privately as described in
[SECURITY.md](SECURITY.md).

Use Python 3.12 and an isolated virtual environment:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m compileall -q scripts integrations
terraform fmt -check -recursive infra
```

The validation workflow also initializes each Terraform root without a
backend, validates its configuration, and runs the mocked Snowflake policy
tests. These checks do not require cloud credentials and do not prove a live
deployment works.

## Preserve the contracts

- Keep source keys, timestamps, row-level provenance, and attachment bytes
  intact. Do not rewrite evidence to make a test appear to pass.
- Identify generated scenarios explicitly. Synthetic PRs, health scores, and
  feature mappings must not become claims about production fixes or churn.
- Keep customer contracts at contract grain when joining one-to-many records.
  Do not multiply ARR by the number of issues, cases, or commits.
- Parameterize deployment targets. Never bake a developer's token, absolute
  home-directory path, tenant, or workspace into a reusable deployment.
- Treat existing cloud resources as owned state. Plans that replace or destroy
  resources require explicit review; do not use a test to delete a shared demo.
- Update the architecture and runbooks when the deployed behavior changes.
- Treat Terraform state, backups and saved plans as credential material.
  Provider-computed Storage keys can exist without explicit secret inputs.
  Keep them owner-only and outside Git, test fixtures and delivery assets.

## Submit a pull request

Use a focused branch and explain the problem, resulting behavior, and tests.
Include a small source-grounded example when the answer semantics change.
Record live verification separately from offline tests, with the commit,
environment, UTC time, result, and limitations. Sanitize evidence before
committing it.

Changes to authentication, authorization, data handling, infrastructure, or
release automation need a reviewer to inspect those boundaries directly.
Do not publish client records or environment secrets in screenshots or logs.

By submitting a contribution, you agree to license your original contribution
under the repository's [MIT license](LICENSE). Keep third-party notices and
licenses intact. Microsoft architecture icons retain their own terms.
