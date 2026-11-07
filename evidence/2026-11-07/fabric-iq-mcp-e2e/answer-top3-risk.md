The three highest-risk accounts are all marked **High** for the synthetic **RenewalConcern** signal (each signal states the customer seeks a resolution before renewal). This tier is **not** a churn probability, and none has an explicit nonrenewal flag.

1. **Summit Payments** — account `acct-86`  
   - **ARR:** `USD 78,000.00` on active contract `demo-contract-acct-86`; renewal date **2027-05-03**.  
   - **Retention signal:** `demo-signal-acct-86`, snapshot **2026-11-04**.  
   - **Jira / feature demand:** `MD-386` — **In Progress** (StatusGroup **Open**); synthetic demand `demo-demand-MD-386`, feature `demo-feature-kyc` (**KYC and identity checks**).  
   - **Linked support case:** `ticket-3197` — **Closed** (support snapshot **2026-09-23**). The case is closed even though the linked Jira item remains open.

2. **Cairn Group** — account `acct-493`  
   - **ARR:** `USD 132,000.00` on active contract `demo-contract-acct-493`; renewal date **2026-11-18**.  
   - **Retention signal:** `demo-signal-acct-493`, snapshot **2026-11-04**.  
   - **Jira / feature demand:** `PA-577` — **Blocked** (StatusGroup **Open**); synthetic demand `demo-demand-PA-577`, feature `demo-feature-ledger` (**Ledger and statements**).  
   - **Linked support case:** `ticket-14660` — **Closed** (support snapshot **2026-09-23**).

3. **Allerton Worldwide** — account `acct-429`  
   - **ARR:** `USD 60,000.00` on active contract `demo-contract-acct-429`; renewal date **2026-12-04**.  
   - **Retention signal:** `demo-signal-acct-429`, snapshot **2026-11-04**.  
   - **Jira / feature demand:** `CA-2389` — **In Progress** (StatusGroup **Open**); synthetic demand `demo-demand-CA-2389`, feature `demo-feature-sso` (**Enterprise access and SSO**).  
   - **Linked support case:** `ticket-12609` — **Closed** (support snapshot **2026-09-23**).

All Snowflake data in this Company Brain is synthetic: contract values (including ARR and renewal dates), customer health observations, retention signals, the product feature catalog, issue-to-feature links, and customer feature-demand records. Jira issues and support cases are dated ingested snapshots, not a live status feed. Synthetic feature-demand and catalog records do not establish actual customer requests or roadmap commitments.

File(s) result_0.json were generated as a result of the query.
