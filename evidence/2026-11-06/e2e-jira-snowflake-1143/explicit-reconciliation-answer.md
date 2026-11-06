```csv
ACCOUNT_ID,CONTRACT_ID,ARR_USD,CURRENCY,RENEWAL_DATE,OBSERVATION_DATE,HEALTH_SCORE,ISSUE_KEY,JiraStatus,FEATURE_ID,FEATURE_NAME,CaseId,SupportCaseStatus,IS_SYNTHETIC
acct-278,demo-contract-acct-278,60000.0000000000,USD,2027-05-03T00:00:00,2026-11-04T00:00:00,85.0000000000,CA-2495,To Do,demo-feature-kyc,KYC and identity checks,ticket-8446,Closed,true
acct-278,demo-contract-acct-278,60000.0000000000,USD,2027-05-03T00:00:00,2026-11-04T00:00:00,85.0000000000,LS-1697,Blocked,demo-feature-merchant,Merchant experience,ticket-8502,Closed,true
```

**Exact key reconciliation:** `acct-278` / `acct-278`; issue keys `CA-2495` and `LS-1697`; feature keys `demo-feature-kyc` and `demo-feature-merchant`. Both support cases explicitly link to their listed Jira issues and are **Closed**, while the Jira work remains open (`To Do` and `Blocked`, respectively).

**Record keys cited:** contract `demo-contract-acct-278`; cases `ticket-8446`, `ticket-8502`; issues `CA-2495`, `LS-1697`; features `demo-feature-kyc`, `demo-feature-merchant`.

All contract, health, feature-demand, and product-feature facts are marked **synthetic** (`IS_SYNTHETIC=true`; scenario `ARVELIS_SYNTHETIC_RETENTION_20261104_V1`, snapshot `2026-11-04T00:00:00`). The customer/support snapshot is `2026-09-23T14:48:18.924763+00:00`. The health score is a dated synthetic observation, **not** a churn probability. No production fix or deployment is implied by the linked Jira work.

File(s) result_0.json, result_1.json were generated as a result of the query.
