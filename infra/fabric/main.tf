# Shared workspace/capacity are read only: no resize, resume, suspension or deletion.
data "fabric_workspace" "existing" { id = var.workspace_id }

resource "fabric_lakehouse" "snowflake" {
  count                     = var.manage_landing_lakehouse ? 1 : 0
  workspace_id              = data.fabric_workspace.existing.id
  display_name              = var.landing_lakehouse_name
  definition_update_enabled = false
  lifecycle {
    prevent_destroy = true
    ignore_changes  = [description]
  }
}

moved {
  from = fabric_lakehouse.snowflake
  to   = fabric_lakehouse.snowflake[0]
}
resource "fabric_lakehouse" "engineering" {
  workspace_id              = data.fabric_workspace.existing.id
  display_name              = var.engineering_lakehouse_name
  definition_update_enabled = false
  lifecycle {
    prevent_destroy = true
    ignore_changes  = [description]
  }
}

# Metadata adoption only. Fabric provider 1.14.0 cannot represent this project's
# Generation 2 TMDL ontology or its data-agent ontology-context definition paths.
# Exported definitions and the REST deployment workflow remain the source of truth.
resource "fabric_ontology" "engineering" {
  workspace_id              = data.fabric_workspace.existing.id
  display_name              = var.ontology_name
  definition_update_enabled = false
  lifecycle {
    prevent_destroy = true
    ignore_changes  = [description]
  }
}
resource "fabric_data_agent" "engineering" {
  workspace_id              = data.fabric_workspace.existing.id
  display_name              = var.data_agent_name
  definition_update_enabled = false
  lifecycle {
    prevent_destroy = true
    ignore_changes  = [description]
  }
}
resource "fabric_data_pipeline" "snowflake" {
  count        = var.manage_snowflake_pipeline ? 1 : 0
  workspace_id = data.fabric_workspace.existing.id
  display_name = var.snowflake_pipeline_name
  format       = "Default"
  definition = {
    "pipeline-content.json" = {
      source = var.snowflake_pipeline_definition_path
      tokens = var.snowflake_pipeline_tokens
    }
  }
  lifecycle {
    prevent_destroy = true
    ignore_changes  = [description]
  }
}
