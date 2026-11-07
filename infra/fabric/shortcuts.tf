variable "snowflake_mirror" {
  description = "Existing six-table native Snowflake mirror and its reviewed definition. Null preserves the legacy Copy layout."
  type = object({
    id              = string
    name            = string
    definition_path = string
  })
  default  = null
  nullable = true
}

variable "onelake_shortcuts" {
  description = "Explicit existing internal shortcuts in the sole engineering lakehouse. Targets must be verified before adoption."
  type = map(object({
    name                = string
    path                = string
    target_workspace_id = string
    target_item_id      = string
    target_path         = string
  }))
  default = {}
}

resource "fabric_mirrored_database" "snowflake" {
  count                     = var.snowflake_mirror == null ? 0 : 1
  workspace_id              = var.workspace_id
  display_name              = var.snowflake_mirror.name
  format                    = "Default"
  definition_update_enabled = false
  definition = {
    "mirroring.json" = {
      source          = var.snowflake_mirror.definition_path
      processing_mode = "None"
    }
  }
  lifecycle {
    prevent_destroy = true
    ignore_changes  = [description]
  }
}

resource "fabric_shortcut" "source" {
  for_each                 = var.onelake_shortcuts
  workspace_id             = var.workspace_id
  item_id                  = fabric_lakehouse.engineering.id
  name                     = each.value.name
  path                     = each.value.path
  shortcut_conflict_policy = "Abort"
  target = {
    onelake = {
      workspace_id = each.value.target_workspace_id
      item_id      = each.value.target_item_id
      path         = each.value.target_path
    }
  }
  lifecycle {
    prevent_destroy = true
    # Request-only conflict behavior is not returned by the shortcut GET API.
    # Keep Abort for creation without rewriting an imported, unchanged target.
    ignore_changes = [shortcut_conflict_policy]
  }
}

import {
  for_each = var.snowflake_mirror == null ? {} : { snowflake = var.snowflake_mirror }
  to       = fabric_mirrored_database.snowflake[0]
  id       = "${var.workspace_id}/${each.value.id}"
}

import {
  for_each = var.onelake_shortcuts
  to       = fabric_shortcut.source[each.key]
  id       = "${var.workspace_id}/${var.existing_engineering_lakehouse_id}/${each.value.path}/${each.value.name}"
}
