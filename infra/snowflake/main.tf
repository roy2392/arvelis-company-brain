locals {
  tables = jsondecode(file("${path.module}/tables.json"))
  reader_public_key = replace(replace(replace(trimspace(file(var.reader_rsa_public_key_file)),
  "-----BEGIN PUBLIC KEY-----", ""), "-----END PUBLIC KEY-----", ""), "/\\s+/", "")
}

resource "snowflake_database" "demo" {
  name = var.database_name
  lifecycle { prevent_destroy = true }
}
resource "snowflake_schema" "demo" {
  database            = snowflake_database.demo.name
  name                = var.schema_name
  is_transient        = "false"
  with_managed_access = "false"
  lifecycle { prevent_destroy = true }
}
resource "snowflake_table" "source" {
  for_each                    = local.tables
  database                    = snowflake_database.demo.name
  schema                      = snowflake_schema.demo.name
  name                        = each.key
  change_tracking             = var.enable_fabric_mirroring
  data_retention_time_in_days = snowflake_schema.demo.data_retention_time_in_days
  dynamic "column" {
    for_each = each.value.columns
    content {
      name     = column.value.name
      type     = column.value.type
      nullable = column.value.nullable
    }
  }
  # Retains the existing informational keys. Snowflake standard-table primary
  # keys are not uniqueness enforcement; data validation checks uniqueness.
  primary_key { keys = each.value.primary_key }
  lifecycle {
    prevent_destroy = true
    ignore_changes  = [primary_key]
  }
}
resource "snowflake_account_role" "reader" {
  name = var.reader_role_name
  lifecycle { prevent_destroy = true }
}
resource "snowflake_service_user" "reader" {
  name                           = var.reader_user_name
  login_name                     = var.reader_user_name
  display_name                   = var.reader_user_name
  comment                        = var.enable_fabric_mirroring ? "Six-table synthetic Arvelis Fabric mirror; SELECT plus scoped stream creation; original expiry retained" : "Read-only six-table synthetic Arvelis Fabric demo; expires after 30 days"
  disabled                       = "false"
  default_role                   = snowflake_account_role.reader.name
  default_warehouse              = var.warehouse_name
  default_secondary_roles_option = "NONE"
  days_to_expiry                 = var.reader_days_to_expiry
  rsa_public_key                 = local.reader_public_key
  lifecycle {
    prevent_destroy = true
    # These countdowns are intentionally not refreshed by the provider. Preserve
    # the approved expiration and leave temporary login locks to Snowflake;
    # adoption must not renew the lifetime or issue UNSET MINS_TO_UNLOCK.
    ignore_changes = [days_to_expiry, mins_to_unlock]
    precondition {
      condition     = !strcontains(file(var.reader_rsa_public_key_file), "PRIVATE KEY")
      error_message = "The public key input must never contain a private key."
    }
  }
}
resource "snowflake_grant_account_role" "reader" {
  role_name = snowflake_account_role.reader.name
  user_name = snowflake_service_user.reader.name
}
resource "snowflake_grant_privileges_to_account_role" "warehouse_usage" {
  account_role_name = snowflake_account_role.reader.name
  privileges        = ["USAGE"]
  with_grant_option = false
  on_account_object {
    object_type = "WAREHOUSE"
    object_name = var.warehouse_name
  }
}
resource "snowflake_grant_privileges_to_account_role" "database_usage" {
  account_role_name = snowflake_account_role.reader.name
  privileges        = ["USAGE"]
  with_grant_option = false
  on_account_object {
    object_type = "DATABASE"
    object_name = snowflake_database.demo.name
  }
}
resource "snowflake_grant_privileges_to_account_role" "schema_usage" {
  account_role_name = snowflake_account_role.reader.name
  privileges        = ["USAGE"]
  with_grant_option = false
  on_schema { schema_name = snowflake_schema.demo.fully_qualified_name }
}
resource "snowflake_grant_privileges_to_account_role" "table_select" {
  for_each          = snowflake_table.source
  account_role_name = snowflake_account_role.reader.name
  privileges        = ["SELECT"]
  with_grant_option = false
  on_schema_object {
    object_type = "TABLE"
    object_name = each.value.fully_qualified_name
  }
}

# Mirroring creates change streams in this one demo schema. It receives no
# table ownership, data-write privileges, future SELECT grants or new lifetime.
resource "snowflake_grant_privileges_to_account_role" "mirror_stream" {
  count             = var.enable_fabric_mirroring ? 1 : 0
  account_role_name = snowflake_account_role.reader.name
  privileges        = ["CREATE STREAM"]
  with_grant_option = false
  on_schema { schema_name = snowflake_schema.demo.fully_qualified_name }
}
