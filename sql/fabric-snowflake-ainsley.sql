-- Run against ArvelisSnowflakeLanding's SQL analytics endpoint.
-- Cross-database references require access to ArvelisEngineeringData.
-- All Snowflake facts are synthetic scenarios. ARR repeats per issue: do not sum it.
WITH LatestHealth AS (
    SELECT ACCOUNT_ID, OBSERVATION_DATE, HEALTH_SCORE, HEALTH_ID,
           ROW_NUMBER() OVER (PARTITION BY ACCOUNT_ID ORDER BY OBSERVATION_DATE DESC, HEALTH_ID) AS row_number
    FROM dbo.CUSTOMER_HEALTH_DAILY
)
SELECT c.ACCOUNT_ID, c.ACCOUNT_NAME, c.CONTRACT_ID, c.ARR_USD, c.CURRENCY,
       c.RENEWAL_DATE, h.OBSERVATION_DATE, h.HEALTH_SCORE, h.HEALTH_ID,
       d.ISSUE_KEY, j.Status AS JiraStatus, j.StatusGroup,
       f.FEATURE_ID, f.FEATURE_NAME,
       sc.CaseId, sc.Status AS SupportCaseStatus,
       c.IS_SYNTHETIC, c.SCENARIO_ID, c.SNAPSHOT_AT
FROM dbo.CUSTOMER_CONTRACTS AS c
LEFT JOIN LatestHealth AS h ON h.ACCOUNT_ID = c.ACCOUNT_ID AND h.row_number = 1
LEFT JOIN dbo.FEATURE_DEMAND AS d ON d.ACCOUNT_ID = c.ACCOUNT_ID
LEFT JOIN dbo.PRODUCT_FEATURES AS f ON f.FEATURE_ID = d.FEATURE_ID
LEFT JOIN ArvelisEngineeringData.dbo.jira_issues AS j ON j.IssueKey = d.ISSUE_KEY
LEFT JOIN ArvelisEngineeringData.dbo.case_issues AS ci ON ci.IssueKey = j.IssueKey
LEFT JOIN ArvelisEngineeringData.dbo.support_cases AS sc
       ON sc.CaseId = ci.CaseId AND sc.AccountId = c.ACCOUNT_ID
WHERE c.ACCOUNT_ID = 'acct-278'
ORDER BY d.ISSUE_KEY, sc.CaseId;
