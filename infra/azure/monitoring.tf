variable "enable_monitoring" {
  type        = bool
  default     = false
  description = "Enable scoped query-failure and zero-replica alerts after the service exists. Empty action groups mean portal alerts only, not paging."
  validation {
    condition     = !var.enable_monitoring || var.enable_service
    error_message = "Monitoring requires enable_service=true; leave it disabled during foundation bootstrap."
  }
}

variable "monitoring_action_group_ids" {
  type        = set(string)
  default     = []
  description = "Existing, separately approved Azure Monitor action groups. This module creates no recipients or notification destinations."
  validation {
    condition = alltrue([for id in var.monitoring_action_group_ids : can(regex(
      "^/subscriptions/[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}/resourceGroups/[^/[:space:]?#]+/providers/Microsoft\\.Insights/actionGroups/[^/[:space:]?#]+$", id
    ))])
    error_message = "Action groups must be canonical ARM action-group resource IDs without query strings, fragments, or credentials."
  }
}

locals {
  monitoring_count = var.enable_monitoring && var.enable_service ? 1 : 0
  # Return only time and a fixed category, never raw logs or query content.
  failed_queries_query = <<-KQL
    ContainerAppConsoleLogs_CL
    | where TimeGenerated > ago(5m)
    | where ContainerAppName_s == ${jsonencode(var.container_app_name)}
    | where Log_s contains "query_finished status=failed"
        or (Log_s contains "upstream_result route=" and Log_s contains "is_error=True")
    | project TimeGenerated, FailureKind = iff(Log_s contains "query_finished status=failed", "query_failed", "upstream_tool_error")
  KQL
}

# A dedicated identity keeps alert evaluation independent of an operator's
# session without granting the application runtime access to operational logs.
resource "azurerm_user_assigned_identity" "monitoring" {
  count               = local.monitoring_count
  name                = "${var.container_app_name}-monitoring"
  resource_group_name = azurerm_resource_group.mcp.name
  location            = azurerm_resource_group.mcp.location
  tags                = var.tags
}

resource "azurerm_role_assignment" "monitoring_logs" {
  count                = local.monitoring_count
  scope                = azurerm_log_analytics_workspace.mcp.id
  role_definition_name = "Log Analytics Reader"
  principal_id         = azurerm_user_assigned_identity.monitoring[0].principal_id
}

resource "azurerm_monitor_scheduled_query_rules_alert_v2" "failed_queries" {
  count                   = local.monitoring_count
  name                    = "${var.container_app_name}-failed-queries"
  display_name            = "Company Brain query failures"
  description             = "A query failed or Fabric returned a tool error. Inspect safe diagnostics and Fabric capacity. Portal-only unless approved action groups are configured."
  resource_group_name     = azurerm_resource_group.mcp.name
  location                = azurerm_resource_group.mcp.location
  scopes                  = [azurerm_log_analytics_workspace.mcp.id]
  enabled                 = true
  severity                = 2
  evaluation_frequency    = "PT5M"
  window_duration         = "PT5M"
  auto_mitigation_enabled = true
  skip_query_validation   = false
  tags                    = var.tags

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.monitoring[0].id]
  }
  criteria {
    query                   = local.failed_queries_query
    time_aggregation_method = "Count"
    operator                = "GreaterThan"
    threshold               = 0
    failing_periods {
      minimum_failing_periods_to_trigger_alert = 1
      number_of_evaluation_periods             = 1
    }
  }
  dynamic "action" {
    for_each = length(var.monitoring_action_group_ids) > 0 ? [true] : []
    content {
      action_groups = sort(tolist(var.monitoring_action_group_ids))
    }
  }
  depends_on = [azurerm_role_assignment.monitoring_logs]
}

resource "azurerm_monitor_metric_alert" "no_replicas" {
  count               = local.monitoring_count
  name                = "${var.container_app_name}-no-replicas"
  description         = "No replica count above zero was observed in five minutes. Missing metrics, external reachability, and Fabric readiness require separate checks."
  resource_group_name = azurerm_resource_group.mcp.name
  scopes              = [azurerm_container_app.mcp[0].id]
  enabled             = true
  severity            = 1
  frequency           = "PT1M"
  window_size         = "PT5M"
  auto_mitigate       = true
  tags                = var.tags

  criteria {
    metric_namespace       = "Microsoft.App/containerapps"
    metric_name            = "Replicas"
    aggregation            = "Maximum"
    operator               = "LessThan"
    threshold              = 1
    skip_metric_validation = false
  }
  dynamic "action" {
    for_each = var.monitoring_action_group_ids
    content {
      action_group_id = action.value
    }
  }
}

output "monitoring" {
  value = {
    enabled                    = var.enable_monitoring
    failed_queries_alert_id    = try(azurerm_monitor_scheduled_query_rules_alert_v2.failed_queries[0].id, null)
    no_replicas_alert_id       = try(azurerm_monitor_metric_alert.no_replicas[0].id, null)
    configured_action_groups   = length(var.monitoring_action_group_ids)
    notification_configuration = length(var.monitoring_action_group_ids) == 0 ? "portal-only; no paging" : "existing approved action groups"
  }
}
