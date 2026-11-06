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
variable "fabric_agent_tool_name" {
  type    = string
  default = "DataAgent_ArvelisEngineeringAgent"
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
}
variable "tags" {
  type = map(string)
  default = {
    project     = "arvelis-company-brain"
    environment = "production"
    managed-by  = "terraform"
  }
}
