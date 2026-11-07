variable "ontology_refresh_grant_diagnostic_enabled" {
  type        = bool
  default     = false
  description = "Temporary same-app, same-scope memory-only refresh-grant comparison after an ontology MCP initialization authorization failure. It does not replace the original request or add consent."
}

variable "ontology_auth_code_diagnostic_until" {
  type        = number
  default     = 0
  description = "Temporary same-backend authorization-code control expiry as absolute Unix seconds; zero disables. Deployment helper/runtime restrict a new window to fifteen minutes. No redirect or consent is created by Terraform."
  validation {
    condition     = var.ontology_auth_code_diagnostic_until >= 0 && floor(var.ontology_auth_code_diagnostic_until) == var.ontology_auth_code_diagnostic_until && (var.ontology_auth_code_diagnostic_until == 0 || var.enable_service)
    error_message = "Use zero or nonnegative integer Unix seconds in an enabled service configuration."
  }
}

variable "ontology_auth_code_trust_aca_ingress" {
  type        = bool
  default     = false
  description = "Trust only ACA's overwritten X-Forwarded-Proto header for the temporary diagnostic callback, behind this module's HTTPS-only HTTP ingress. Does not change ordinary MCP authorization."
}
