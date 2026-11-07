variable "organization_name" {
  type    = string
  default = "ASJBPBU"
}
variable "account_name" {
  type    = string
  default = "OW16151"
}
variable "database_name" {
  type    = string
  default = "ARVELIS_FABRIC_DEMO"
}
variable "schema_name" {
  type    = string
  default = "V20261104"
}
variable "warehouse_name" {
  description = "Existing warehouse to reuse. Terraform does not create or resize it."
  type        = string
  default     = "SNOWFLAKE_LEARNING_WH"
}
variable "reader_role_name" {
  type    = string
  default = "ARVELIS_FABRIC_READONLY"
}
variable "reader_user_name" {
  type    = string
  default = "ARVELIS_FABRIC_READER"
}
variable "reader_rsa_public_key_file" {
  description = "Absolute path to the existing reader's RSA public key PEM. Never a private key."
  type        = string
  validation {
    condition     = can(regex("^/", var.reader_rsa_public_key_file))
    error_message = "Provide an absolute path to the public key PEM."
  }
}
variable "reader_days_to_expiry" {
  description = "Initial lifetime for a new identity. Existing expiry is preserved; renew separately and explicitly."
  type        = number
  default     = 30
  validation {
    condition     = var.reader_days_to_expiry > 0 && var.reader_days_to_expiry <= 90
    error_message = "Use a temporary demo identity with expiry between 1 and 90 days."
  }
}
variable "adopt_existing_data" {
  description = "Import the November source database, schema and six tables before making changes."
  type        = bool
  default     = true
}
variable "adopt_existing_reader" {
  description = "Set true once the reader user and role already exist. Imports them rather than recreating them."
  type        = bool
  default     = false
}

variable "enable_fabric_mirroring" {
  description = "Enable change tracking on the six demo tables and CREATE STREAM in their schema. Does not expand table SELECT or renew the reader."
  type        = bool
  default     = false
}
