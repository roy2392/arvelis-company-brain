```csv
ACCOUNT_ID,CONTRACT_ID,ARR_USD,CURRENCY,RENEWAL_DATE,OBSERVATION_DATE,HEALTH_SCORE,ISSUE_KEY,JiraStatus,FEATURE_ID,FEATURE_NAME,CaseId,SupportCaseStatus,IS_SYNTHETIC
acct-278,demo-contract-acct-278,60000,USD,2027-05-03,2026-11-04,85,CA-2495,To Do,demo-feature-kyc,KYC and identity checks,ticket-8446,Closed,true
acct-278,demo-contract-acct-278,60000,USD,2027-05-03,2026-11-04,85,LS-1697,Blocked,demo-feature-merchant,Merchant experience,ticket-8502,Closed,true
```

**Record-key traceability**
- Account: `acct-278` (Ainsley Financial)
- Contract: `demo-contract-acct-278`
- Explicit account-to-case-to-issue links: `ticket-8446` → `CA-2495`; `ticket-8502` → `LS-1697`
- Features: `demo-feature-kyc`; `demo-feature-merchant`

The contract, health observation, feature demand, issue-feature mapping, and product-feature records are all explicitly marked **synthetic**. The Jira-linked engineering snapshot reports `SnapshotAt` `2026-09-23T14:48:18.924763+00:00`; the latest health observation is dated `2026-11-04`. The support cases are closed, while their linked Jira issues remain open (`To Do` and `Blocked` respectively). No churn probability or production-fix conclusion is implied.

File(s) result_0.json, result_1.json, result_2.json were generated as a result of the query.
