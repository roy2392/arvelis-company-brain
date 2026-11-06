# Import blocks make adoption explicit and visible in terraform plan.
import {
  for_each = var.adopt_existing_data ? toset(["demo"]) : toset([])
  to       = snowflake_database.demo
  id       = "\"${var.database_name}\""
}
import {
  for_each = var.adopt_existing_data ? toset(["demo"]) : toset([])
  to       = snowflake_schema.demo
  id       = "\"${var.database_name}\".\"${var.schema_name}\""
}
import {
  for_each = var.adopt_existing_data ? local.tables : {}
  to       = snowflake_table.source[each.key]
  id       = "${var.database_name}|${var.schema_name}|${each.key}"
}
import {
  for_each = var.adopt_existing_reader ? toset(["reader"]) : toset([])
  to       = snowflake_account_role.reader
  id       = "\"${var.reader_role_name}\""
}
import {
  for_each = var.adopt_existing_reader ? toset(["reader"]) : toset([])
  to       = snowflake_service_user.reader
  id       = "\"${var.reader_user_name}\""
}

# When the live setup created the reader, adopt every exact grant as well.
import {
  for_each = var.adopt_existing_reader ? toset(["reader"]) : toset([])
  to       = snowflake_grant_account_role.reader
  id       = "\"${var.reader_role_name}\"|USER|\"${var.reader_user_name}\""
}
import {
  for_each = var.adopt_existing_reader ? toset(["reader"]) : toset([])
  to       = snowflake_grant_privileges_to_account_role.warehouse_usage
  id       = "\"${var.reader_role_name}\"|false|false|USAGE|OnAccountObject|WAREHOUSE|\"${var.warehouse_name}\""
}
import {
  for_each = var.adopt_existing_reader ? toset(["reader"]) : toset([])
  to       = snowflake_grant_privileges_to_account_role.database_usage
  id       = "\"${var.reader_role_name}\"|false|false|USAGE|OnAccountObject|DATABASE|\"${var.database_name}\""
}
import {
  for_each = var.adopt_existing_reader ? toset(["reader"]) : toset([])
  to       = snowflake_grant_privileges_to_account_role.schema_usage
  id       = "\"${var.reader_role_name}\"|false|false|USAGE|OnSchema|OnSchema|\"${var.database_name}\".\"${var.schema_name}\""
}
import {
  for_each = var.adopt_existing_reader ? local.tables : {}
  to       = snowflake_grant_privileges_to_account_role.table_select[each.key]
  id       = "\"${var.reader_role_name}\"|false|false|SELECT|OnSchemaObject|OnObject|TABLE|\"${var.database_name}\".\"${var.schema_name}\".\"${each.key}\""
}
