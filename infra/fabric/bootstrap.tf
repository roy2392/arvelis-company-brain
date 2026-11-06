# Optional adoption of all upstream items created by deploy_fabric_solution.py.
# An empty map retains the original five-item adoption stack unchanged.
variable "bootstrap_items" {
  type = map(object({
    id              = string
    name            = string
    definition_path = optional(string)
  }))
  default = {}
}

resource "fabric_eventhouse" "bootstrap" {
  for_each                  = { for k, v in var.bootstrap_items : k => v if k == "eventhouse" }
  workspace_id              = var.workspace_id
  display_name              = each.value.name
  definition_update_enabled = false
  lifecycle {
    prevent_destroy = true
    ignore_changes  = [description, configuration]
  }
}
resource "fabric_kql_database" "bootstrap" {
  for_each     = { for k, v in var.bootstrap_items : k => v if k == "events" }
  workspace_id = var.workspace_id
  display_name = each.value.name
  configuration = {
    database_type = "ReadWrite"
    eventhouse_id = var.bootstrap_items["eventhouse"].id
  }
  lifecycle {
    prevent_destroy = true
    # Configuration is create-only and is not reconstructed during import by
    # Fabric provider 1.14.0. Check the actual read-back properties below.
    ignore_changes = [description, configuration]
    postcondition {
      condition     = self.properties.database_type == "ReadWrite" && self.properties.eventhouse_id == var.bootstrap_items["eventhouse"].id
      error_message = "The adopted KQL database must remain a ReadWrite database in the reviewed Eventhouse."
    }
  }
}
resource "fabric_notebook" "bootstrap" {
  for_each     = { for k, v in var.bootstrap_items : k => v if k == "normalization" }
  workspace_id = var.workspace_id
  display_name = each.value.name
  format       = "ipynb"
  definition = {
    "notebook-content.ipynb" = {
      source          = each.value.definition_path
      processing_mode = "None"
    }
  }
  lifecycle {
    prevent_destroy = true
    ignore_changes  = [description]
  }
}
resource "fabric_data_pipeline" "bootstrap" {
  for_each     = { for k, v in var.bootstrap_items : k => v if contains(["jira_pipeline", "github_pipeline", "refresh"], k) }
  workspace_id = var.workspace_id
  display_name = each.value.name
  format       = "Default"
  definition = {
    "pipeline-content.json" = {
      source          = each.value.definition_path
      processing_mode = "None"
    }
  }
  lifecycle {
    prevent_destroy = true
    ignore_changes  = [description]
  }
}
import {
  for_each = { for k, v in var.bootstrap_items : k => v if k == "eventhouse" }
  to       = fabric_eventhouse.bootstrap[each.key]
  id       = "${var.workspace_id}/${var.bootstrap_items[each.key].id}"
}
import {
  for_each = { for k, v in var.bootstrap_items : k => v if k == "events" }
  to       = fabric_kql_database.bootstrap[each.key]
  id       = "${var.workspace_id}/${var.bootstrap_items[each.key].id}"
}
import {
  for_each = { for k, v in var.bootstrap_items : k => v if k == "normalization" }
  to       = fabric_notebook.bootstrap[each.key]
  id       = "${var.workspace_id}/${var.bootstrap_items[each.key].id}"
}
import {
  for_each = { for k, v in var.bootstrap_items : k => v if contains(["jira_pipeline", "github_pipeline", "refresh"], k) }
  to       = fabric_data_pipeline.bootstrap[each.key]
  id       = "${var.workspace_id}/${var.bootstrap_items[each.key].id}"
}
