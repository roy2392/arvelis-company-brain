variable "tenant_id" {
  type    = string
  default = "6727d7bc-8242-4a79-84c9-3822e01d2d4b"
}
variable "workspace_id" {
  type    = string
  default = "1e8e1b3b-3d46-4c5d-83fb-1a53ac180fb8"
}
variable "landing_lakehouse_name" {
  type    = string
  default = "ArvelisSnowflakeLanding"
}
variable "manage_landing_lakehouse" {
  description = "Legacy two-lakehouse layout only. Disable after verified single-lakehouse cutover and explicit retirement; prevent_destroy blocks accidental removal."
  type        = bool
  default     = true
}
variable "engineering_lakehouse_name" {
  type    = string
  default = "ArvelisEngineeringData"
}
variable "ontology_name" {
  type    = string
  default = "ArvelisEngineeringOntology"
}
variable "data_agent_name" {
  type    = string
  default = "ArvelisEngineeringAgent"
}
variable "existing_landing_lakehouse_id" {
  description = "Existing lakehouse to adopt; set null only for a new empty environment."
  type        = string
  default     = "8880aae7-9b86-4489-82af-bd3ebcef350b"
  nullable    = true
}
variable "existing_engineering_lakehouse_id" {
  description = "Existing normalized Jira/customer/GitHub snapshot. This stack preserves its tables."
  type        = string
  default     = "61f1d4a7-81c1-44e5-a4bc-69b21d9ec078"
}
variable "existing_ontology_id" {
  type    = string
  default = "c4c11c74-682a-450b-aede-97d63961ee34"
}
variable "existing_data_agent_id" {
  type    = string
  default = "0c1f61fb-7547-475e-9f29-71152887ed7d"
}
variable "manage_snowflake_pipeline" {
  description = "Manage the runtime-tested six-table Snowflake pipeline."
  type        = bool
  default     = true
}
variable "snowflake_pipeline_name" {
  type    = string
  default = "ArvelisSnowflakeIngestion"
}
variable "snowflake_pipeline_definition_path" {
  description = "Path relative to this directory, or absolute, to the validated pipeline-content.json."
  type        = string
  default     = "../../fabric/pipelines/snowflake_pipeline.json"
}
variable "snowflake_pipeline_tokens" {
  description = "Non-secret GoTemplate values used by the exported pipeline definition. Never credentials."
  type        = map(string)
  default     = {}
}
variable "existing_snowflake_pipeline_id" {
  description = "Import the pipeline created during the live demo. Null creates a new pipeline when enabled."
  type        = string
  default     = "27bb2eb1-ea61-4456-9b73-42edc5dc9cc5"
}
