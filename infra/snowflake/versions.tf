terraform {
  backend "local" {}
  required_version = ">= 1.7.0, < 2.0.0"
  required_providers {
    snowflake = {
      source  = "snowflakedb/snowflake"
      version = "2.23.0"
    }
  }
}

# Administrator authentication comes from SNOWFLAKE_* environment variables or
# SNOWFLAKE_PROFILE. The Fabric reader must not administer its own identity.
provider "snowflake" {
  organization_name        = var.organization_name
  account_name             = var.account_name
  preview_features_enabled = ["snowflake_table_resource"]
}
