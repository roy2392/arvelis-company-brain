# Provider mocks prevent authentication or cloud writes during this policy test.
mock_provider "snowflake" {}

run "reader_access_is_limited_to_demo_tables" {
  command = plan
  variables {
    adopt_existing_data        = false
    adopt_existing_reader      = false
    reader_rsa_public_key_file = abspath("tests/fixtures/reader.pub")
  }
  assert {
    condition = (
      length(snowflake_table.source) == 6 &&
      length(snowflake_grant_privileges_to_account_role.table_select) == 6 &&
      alltrue([for g in snowflake_grant_privileges_to_account_role.table_select :
      g.privileges == toset(["SELECT"]) && !g.with_grant_option])
    )
    error_message = "The application must receive SELECT on exactly the six demo tables, without delegation."
  }
  assert {
    condition = (
      snowflake_grant_privileges_to_account_role.warehouse_usage.privileges == toset(["USAGE"]) &&
      snowflake_grant_privileges_to_account_role.database_usage.privileges == toset(["USAGE"]) &&
      snowflake_grant_privileges_to_account_role.schema_usage.privileges == toset(["USAGE"]) &&
      snowflake_service_user.reader.default_secondary_roles_option == "NONE" &&
      snowflake_service_user.reader.days_to_expiry == 30
    )
    error_message = "Reader access must remain temporary and must not acquire additional roles or write privileges."
  }
  assert {
    condition     = alltrue([for name, table in local.tables : contains([for c in table.columns : c.name], "IS_SYNTHETIC")])
    error_message = "Every source table must preserve the explicit synthetic-data flag."
  }
}
