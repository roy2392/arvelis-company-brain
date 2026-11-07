variable "ontology_refresh_grant_diagnostic_enabled" {
  type        = bool
  default     = false
  description = "Temporary same-app, same-scope memory-only refresh-grant comparison after an ontology MCP initialization authorization failure. It does not replace the original request or add consent."
}
