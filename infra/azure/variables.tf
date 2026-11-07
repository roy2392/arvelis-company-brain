variable "subscription_id" { type = string }
variable "tenant_id" { type = string }
variable "resource_group_name" {
  type    = string
  default = "rg-arvelis-brain-prod-westus"
}
variable "location" {
  type    = string
  default = "westus"
}
variable "container_app_name" {
  type    = string
  default = "arvelis-brain-mcp"
}
variable "name_prefix" {
  type    = string
  default = "arvelisbrain"
  validation {
    condition     = can(regex("^[a-z][a-z0-9]{2,11}$", var.name_prefix))
    error_message = "Use 3–12 lowercase alphanumeric characters, starting with a letter."
  }
}
variable "operator_object_id" {
  type        = string
  description = "Deployment operator receives Secrets Officer on this vault only, to provision and rotate application credentials outside Terraform."
}
variable "enable_service" {
  type        = bool
  default     = false
  description = "Bootstrap once with false; enable after Entra registration, Key Vault secret, and immutable image exist. Never disable an existing service."
}
variable "image" {
  type        = string
  default     = ""
  description = "Immutable ACR image reference, including @sha256 digest."
}
variable "entra_client_id" {
  type    = string
  default = ""
}
variable "allowed_client_ids" {
  type    = list(string)
  default = []
}
variable "obo_secret_name" {
  type    = string
  default = "mcp-obo-client-secret"
}
variable "fabric_workspace_id" {
  type    = string
  default = ""
}
variable "fabric_ontology_id" {
  type    = string
  default = ""
}
variable "fabric_agent_id" {
  type    = string
  default = ""
}
variable "fabric_landing_lakehouse_id" {
  type        = string
  default     = ""
  description = "Actual Snowflake landing lakehouse ID in the deployed Fabric workspace; required for the service phase."
}
variable "demo_provenance_enabled" {
  type        = bool
  default     = false
  description = "Explicitly label the configured deployment as the Arvelis synthetic reference profile. Leave false for customer data; never inherit the bundled demo identity."
}
variable "ontology_metadata_preflight_enabled" {
  type        = bool
  default     = false
  description = "Temporary read-only diagnostic: compare ontology metadata access with MCP initialization using the same delegated token. No additional permissions are requested."
}
variable "fabric_agent_tool_name" {
  type        = string
  default     = ""
  description = "Exact agent_tool_name from the Fabric bootstrap runtime configuration; no demo-name fallback. Required for the service phase."
  validation {
    condition     = (!var.enable_service && var.fabric_agent_tool_name == "") || can(regex("^DataAgent_[A-Za-z0-9_.-]{1,160}$", var.fabric_agent_tool_name))
    error_message = "Supply the exact generated DataAgent tool name before enabling the service."
  }
}
variable "min_replicas" {
  type    = number
  default = 1
  validation {
    condition     = var.min_replicas >= 1
    error_message = "Keep at least one replica for interactive MCP requests and job processing."
  }
}
variable "max_replicas" {
  type    = number
  default = 2
}
variable "query_ttl_seconds" {
  type    = number
  default = 3600
  validation {
    condition     = var.query_ttl_seconds >= 600 && var.query_ttl_seconds <= 86400 && floor(var.query_ttl_seconds) == var.query_ttl_seconds
    error_message = "Result retention must be an integer between 600 and 86400 seconds."
  }
}
variable "query_timeout_seconds" {
  type    = number
  default = 480
  validation {
    condition     = var.query_timeout_seconds >= 30 && var.query_timeout_seconds <= 500 && floor(var.query_timeout_seconds) == var.query_timeout_seconds
    error_message = "Query timeout must be an integer between 30 and 500 seconds, leaving room for graceful job draining inside the 600-second ACA shutdown window."
  }
}
variable "tags" {
  type = map(string)
  default = {
    project     = "arvelis-company-brain"
    environment = "production"
    managed-by  = "terraform"
  }
}
