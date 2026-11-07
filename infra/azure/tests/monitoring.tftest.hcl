mock_provider "azurerm" {}

variables {
  subscription_id             = "00000000-0000-0000-0000-000000000001"
  tenant_id                   = "00000000-0000-0000-0000-000000000002"
  operator_object_id          = "00000000-0000-0000-0000-000000000003"
  image                       = "example.azurecr.io/brain@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  entra_client_id             = "00000000-0000-0000-0000-000000000004"
  allowed_client_ids          = ["00000000-0000-0000-0000-000000000005"]
  fabric_workspace_id         = "00000000-0000-0000-0000-000000000006"
  fabric_ontology_id          = "00000000-0000-0000-0000-000000000007"
  fabric_agent_id             = "00000000-0000-0000-0000-000000000008"
  fabric_agent_tool_name      = "DataAgent_ClientEngineeringAgent"
  fabric_landing_lakehouse_id = "00000000-0000-0000-0000-000000000009"
}

run "foundation_has_no_monitoring_resources_or_notifications" {
  command = plan
  assert {
    condition = (
      length(azurerm_user_assigned_identity.monitoring) == 0 &&
      length(azurerm_role_assignment.monitoring_logs) == 0 &&
      length(azurerm_monitor_scheduled_query_rules_alert_v2.failed_queries) == 0 &&
      length(azurerm_monitor_metric_alert.no_replicas) == 0 &&
      !output.monitoring.enabled && output.monitoring.configured_action_groups == 0
    )
    error_message = "Foundation bootstrap must not silently create monitoring identities, rules, or notification actions."
  }
}

run "monitoring_cannot_be_enabled_without_service" {
  command = plan
  variables { enable_monitoring = true }
  expect_failures = [var.enable_monitoring]
}

run "alerts_are_scoped_and_have_no_default_notification_actions" {
  command = plan
  # Known, distinct fixture IDs make the scope assertions meaningful at plan.
  override_resource {
    target          = azurerm_log_analytics_workspace.mcp
    override_during = plan
    values = {
      id = "/subscriptions/00000000-0000-0000-0000-000000000001/resourceGroups/fixture/providers/Microsoft.OperationalInsights/workspaces/brain-logs"
    }
  }
  override_resource {
    target          = azurerm_container_app.mcp[0]
    override_during = plan
    values = {
      id = "/subscriptions/00000000-0000-0000-0000-000000000001/resourceGroups/fixture/providers/Microsoft.App/containerApps/brain"
    }
  }
  override_resource {
    target          = azurerm_user_assigned_identity.monitoring[0]
    override_during = plan
    values = {
      id           = "/subscriptions/00000000-0000-0000-0000-000000000001/resourceGroups/fixture/providers/Microsoft.ManagedIdentity/userAssignedIdentities/brain-monitoring"
      principal_id = "00000000-0000-0000-0000-000000000010"
    }
  }
  variables {
    enable_service    = true
    enable_monitoring = true
  }
  assert {
    condition = (
      azurerm_role_assignment.monitoring_logs[0].scope == azurerm_log_analytics_workspace.mcp.id &&
      azurerm_role_assignment.monitoring_logs[0].role_definition_name == "Log Analytics Reader" &&
      azurerm_role_assignment.monitoring_logs[0].principal_id == azurerm_user_assigned_identity.monitoring[0].principal_id &&
      azurerm_monitor_scheduled_query_rules_alert_v2.failed_queries[0].identity[0].identity_ids == toset([azurerm_user_assigned_identity.monitoring[0].id]) &&
      toset(azurerm_monitor_scheduled_query_rules_alert_v2.failed_queries[0].scopes) == toset([azurerm_log_analytics_workspace.mcp.id]) &&
      azurerm_monitor_metric_alert.no_replicas[0].scopes == toset([azurerm_container_app.mcp[0].id])
    )
    error_message = "Alert evaluation must use its own identity and this workspace only; replica monitoring must target only this app."
  }
  assert {
    condition = (
      length(azurerm_monitor_scheduled_query_rules_alert_v2.failed_queries[0].action) == 0 &&
      length(azurerm_monitor_metric_alert.no_replicas[0].action) == 0 &&
      output.monitoring.notification_configuration == "portal-only; no paging"
    )
    error_message = "The default enabled monitoring plan must not notify anyone or call an external destination."
  }
  assert {
    condition = (
      azurerm_monitor_scheduled_query_rules_alert_v2.failed_queries[0].criteria[0].time_aggregation_method == "Count" &&
      azurerm_monitor_scheduled_query_rules_alert_v2.failed_queries[0].criteria[0].threshold == 0 &&
      strcontains(local.failed_queries_query, "query_finished status=failed") &&
      strcontains(local.failed_queries_query, "upstream_result route=") &&
      strcontains(local.failed_queries_query, "is_error=True") &&
      strcontains(local.failed_queries_query, "| project TimeGenerated, FailureKind = iff(") &&
      !strcontains(local.failed_queries_query, "| project Log_s") &&
      !azurerm_monitor_scheduled_query_rules_alert_v2.failed_queries[0].skip_query_validation
    )
    error_message = "Failure alerts must cover terminal jobs and tool errors using bounded output, with service query validation enabled."
  }
  assert {
    condition = (
      azurerm_monitor_metric_alert.no_replicas[0].criteria[0].metric_namespace == "Microsoft.App/containerapps" &&
      azurerm_monitor_metric_alert.no_replicas[0].criteria[0].metric_name == "Replicas" &&
      azurerm_monitor_metric_alert.no_replicas[0].criteria[0].aggregation == "Maximum" &&
      azurerm_monitor_metric_alert.no_replicas[0].criteria[0].operator == "LessThan" &&
      azurerm_monitor_metric_alert.no_replicas[0].criteria[0].threshold == 1 &&
      length(azurerm_monitor_metric_alert.no_replicas[0].criteria[0].dimension) == 0 &&
      !azurerm_monitor_metric_alert.no_replicas[0].criteria[0].skip_metric_validation
    )
    error_message = "Zero-replica detection must use the documented validated metric across revisions, not a stale revision filter."
  }
}

run "only_explicit_existing_action_groups_are_attached" {
  command = plan
  variables {
    enable_service              = true
    enable_monitoring           = true
    monitoring_action_group_ids = ["/subscriptions/00000000-0000-0000-0000-000000000001/resourceGroups/approved-monitoring/providers/Microsoft.Insights/actionGroups/operators"]
  }
  assert {
    condition = (
      length(azurerm_monitor_scheduled_query_rules_alert_v2.failed_queries[0].action) == 1 &&
      toset(azurerm_monitor_scheduled_query_rules_alert_v2.failed_queries[0].action[0].action_groups) == var.monitoring_action_group_ids &&
      toset([for action in azurerm_monitor_metric_alert.no_replicas[0].action : action.action_group_id]) == var.monitoring_action_group_ids
    )
    error_message = "Only the explicitly supplied existing action groups may receive alerts."
  }
}

run "existing_action_groups_require_canonical_resource_ids" {
  command = plan
  variables {
    monitoring_action_group_ids = ["https://example.invalid/notify?token=not-a-resource-id"]
  }
  expect_failures = [var.monitoring_action_group_ids]
}
