locals {
  suffix       = substr(sha256("${var.subscription_id}/${var.resource_group_name}"), 0, 10)
  compact_name = "${var.name_prefix}${local.suffix}"
  mcp_url      = "https://${var.container_app_name}.${azurerm_container_app_environment.mcp.default_domain}/mcp"
  runtime_config = merge({
    tenant_id                      = var.tenant_id
    workspace_id                   = var.fabric_workspace_id
    ontology_id                    = var.fabric_ontology_id
    agent_id                       = var.fabric_agent_id
    agent_tool_name                = var.fabric_agent_tool_name
    snowflake_landing_lakehouse_id = var.fabric_landing_lakehouse_id
    }, var.demo_provenance_enabled ? {
    response_provenance = {
      profile                        = "arvelis-synthetic-snowflake-v1"
      tenant_id                      = var.tenant_id
      workspace_id                   = var.fabric_workspace_id
      agent_id                       = var.fabric_agent_id
      snowflake_landing_lakehouse_id = var.fabric_landing_lakehouse_id
    }
  } : {})
  environment = {
    FABRIC_TENANT_ID                         = var.tenant_id
    FABRIC_WORKSPACE_ID                      = var.fabric_workspace_id
    FABRIC_ONTOLOGY_ID                       = var.fabric_ontology_id
    FABRIC_AGENT_ID                          = var.fabric_agent_id
    FABRIC_AGENT_TOOL_NAME                   = var.fabric_agent_tool_name
    ENTRA_CLIENT_ID                          = var.entra_client_id
    MCP_PUBLIC_URL                           = local.mcp_url
    MCP_REQUIRED_SCOPE                       = "tool.execute"
    MCP_ALLOWED_CLIENT_IDS                   = join(",", var.allowed_client_ids)
    AZURE_CLIENT_ID                          = azurerm_user_assigned_identity.runtime.client_id
    MCP_STORAGE_ACCOUNT_URL                  = azurerm_storage_account.jobs.primary_blob_endpoint
    MCP_STORAGE_CONTAINER                    = azurerm_storage_container.jobs.name
    MCP_QUERY_TTL_SECONDS                    = tostring(var.query_ttl_seconds)
    MCP_QUERY_TIMEOUT_SECONDS                = tostring(var.query_timeout_seconds)
    MCP_ONTOLOGY_METADATA_PREFLIGHT          = tostring(var.ontology_metadata_preflight_enabled)
    MCP_ONTOLOGY_REFRESH_GRANT_DIAGNOSTIC    = tostring(var.ontology_refresh_grant_diagnostic_enabled)
    MCP_ONTOLOGY_AUTH_CODE_DIAGNOSTIC_UNTIL  = tostring(var.ontology_auth_code_diagnostic_until)
    MCP_ONTOLOGY_AUTH_CODE_TRUST_ACA_INGRESS = tostring(var.ontology_auth_code_trust_aca_ingress)
    MCP_DIAGNOSTIC_OPERATOR_ID               = var.ontology_metadata_preflight_enabled || var.ontology_auth_code_diagnostic_until > 0 ? var.operator_object_id : ""
    ARVELIS_CONFIG_JSON                      = jsonencode(local.runtime_config)
  }
}

resource "azurerm_resource_group" "mcp" {
  name     = var.resource_group_name
  location = var.location
  tags     = var.tags
}

resource "azurerm_log_analytics_workspace" "mcp" {
  name                = "${var.container_app_name}-logs"
  resource_group_name = azurerm_resource_group.mcp.name
  location            = azurerm_resource_group.mcp.location
  sku                 = "PerGB2018"
  retention_in_days   = 30
  daily_quota_gb      = 1
  tags                = var.tags
}

resource "azurerm_container_app_environment" "mcp" {
  name                       = "${var.container_app_name}-env"
  resource_group_name        = azurerm_resource_group.mcp.name
  location                   = azurerm_resource_group.mcp.location
  log_analytics_workspace_id = azurerm_log_analytics_workspace.mcp.id
  logs_destination           = "log-analytics"
  tags                       = var.tags
}

resource "azurerm_container_registry" "mcp" {
  name                = local.compact_name
  resource_group_name = azurerm_resource_group.mcp.name
  location            = azurerm_resource_group.mcp.location
  sku                 = "Basic"
  admin_enabled       = false
  tags                = var.tags
}

resource "azurerm_user_assigned_identity" "runtime" {
  name                = "${var.container_app_name}-identity"
  resource_group_name = azurerm_resource_group.mcp.name
  location            = azurerm_resource_group.mcp.location
  tags                = var.tags
}

resource "azurerm_key_vault" "mcp" {
  name                          = "kv${local.compact_name}"
  resource_group_name           = azurerm_resource_group.mcp.name
  location                      = azurerm_resource_group.mcp.location
  tenant_id                     = var.tenant_id
  sku_name                      = "standard"
  soft_delete_retention_days    = 90
  purge_protection_enabled      = true
  rbac_authorization_enabled    = true
  public_network_access_enabled = false
  tags                          = var.tags
  lifecycle { prevent_destroy = true }
}

resource "azurerm_role_assignment" "runtime_secret" {
  scope                = azurerm_key_vault.mcp.id
  role_definition_name = "Key Vault Secrets User"
  principal_id         = azurerm_user_assigned_identity.runtime.principal_id
}

resource "azurerm_role_assignment" "operator_secret" {
  scope                = azurerm_key_vault.mcp.id
  role_definition_name = "Key Vault Secrets Officer"
  principal_id         = var.operator_object_id
}

resource "azurerm_role_assignment" "runtime_pull" {
  scope                = azurerm_container_registry.mcp.id
  role_definition_name = "AcrPull"
  principal_id         = azurerm_user_assigned_identity.runtime.principal_id
}

resource "azurerm_storage_account" "jobs" {
  name                              = "st${local.compact_name}"
  resource_group_name               = azurerm_resource_group.mcp.name
  location                          = azurerm_resource_group.mcp.location
  account_tier                      = "Standard"
  account_replication_type          = "LRS"
  min_tls_version                   = "TLS1_2"
  shared_access_key_enabled         = false
  default_to_oauth_authentication   = true
  allow_nested_items_to_be_public   = false
  public_network_access             = "Disabled"
  infrastructure_encryption_enabled = true
  blob_properties {
    versioning_enabled = false
  }
  tags = var.tags
  lifecycle { prevent_destroy = true }
}

resource "azurerm_storage_container" "jobs" {
  name                  = "mcp-jobs"
  storage_account_id    = azurerm_storage_account.jobs.id
  container_access_type = "private"
}

resource "azurerm_storage_management_policy" "jobs" {
  storage_account_id = azurerm_storage_account.jobs.id
  rule {
    name    = "expire-job-results"
    enabled = true
    filters {
      prefix_match = ["${azurerm_storage_container.jobs.name}/"]
      blob_types   = ["blockBlob"]
    }
    actions {
      base_blob { delete_after_days_since_modification_greater_than = 1 }
    }
  }
}

resource "azurerm_role_assignment" "runtime_jobs" {
  scope                = azurerm_storage_container.jobs.id
  role_definition_name = "Storage Blob Data Contributor"
  principal_id         = azurerm_user_assigned_identity.runtime.principal_id
}

resource "azurerm_monitor_diagnostic_setting" "vault" {
  name                       = "audit"
  target_resource_id         = azurerm_key_vault.mcp.id
  log_analytics_workspace_id = azurerm_log_analytics_workspace.mcp.id
  enabled_log { category = "AuditEvent" }
  enabled_metric { category = "AllMetrics" }
}

resource "azurerm_container_app" "mcp" {
  count                        = var.enable_service ? 1 : 0
  name                         = var.container_app_name
  resource_group_name          = azurerm_resource_group.mcp.name
  container_app_environment_id = azurerm_container_app_environment.mcp.id
  revision_mode                = "Single"
  tags                         = var.tags
  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.runtime.id]
  }
  registry {
    server   = azurerm_container_registry.mcp.login_server
    identity = azurerm_user_assigned_identity.runtime.id
  }
  secret {
    name                = "obo-client-secret"
    key_vault_secret_id = "${azurerm_key_vault.mcp.vault_uri}secrets/${var.obo_secret_name}"
    identity            = azurerm_user_assigned_identity.runtime.id
  }
  ingress {
    external_enabled           = true
    allow_insecure_connections = false
    target_port                = 8000
    transport                  = "http"
    traffic_weight {
      percentage      = 100
      latest_revision = true
    }
  }
  template {
    min_replicas                     = var.min_replicas
    max_replicas                     = var.max_replicas
    termination_grace_period_seconds = 600
    cooldown_period_in_seconds       = 600
    http_scale_rule {
      name                = "concurrent-requests"
      concurrent_requests = "10"
    }
    container {
      name   = "mcp"
      image  = var.image
      cpu    = 0.5
      memory = "1Gi"
      dynamic "env" {
        for_each = local.environment
        content {
          name  = env.key
          value = env.value
        }
      }
      env {
        name        = "ENTRA_CLIENT_SECRET"
        secret_name = "obo-client-secret"
      }
      liveness_probe {
        transport        = "HTTP"
        port             = 8000
        path             = "/healthz"
        initial_delay    = 10
        interval_seconds = 30
        timeout          = 5
      }
      readiness_probe {
        transport        = "HTTP"
        port             = 8000
        path             = "/readyz"
        interval_seconds = 10
        timeout          = 5
      }
      startup_probe {
        transport               = "HTTP"
        port                    = 8000
        path                    = "/healthz"
        interval_seconds        = 5
        timeout                 = 5
        failure_count_threshold = 30
      }
    }
  }
  lifecycle {
    prevent_destroy = true
    precondition {
      condition     = can(regex("^[^[:space:]]+@sha256:[a-f0-9]{64}$", var.image))
      error_message = "Deploy an immutable image digest, never a mutable tag."
    }
    precondition {
      condition     = alltrue([for id in concat([var.tenant_id, var.entra_client_id, var.fabric_workspace_id, var.fabric_ontology_id, var.fabric_agent_id, var.fabric_landing_lakehouse_id], var.allowed_client_ids) : can(regex("^[a-fA-F0-9]{8}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-[a-fA-F0-9]{12}$", id))]) && length(var.allowed_client_ids) > 0
      error_message = "Service deployment requires canonical tenant/backend/allowed-client GUIDs and actual Fabric workspace, ontology, agent and landing lakehouse GUIDs."
    }
    precondition {
      condition     = var.max_replicas >= var.min_replicas
      error_message = "max_replicas must be at least min_replicas."
    }
    precondition {
      condition     = var.ontology_auth_code_diagnostic_until == 0 || (var.min_replicas == 1 && var.max_replicas == 1)
      error_message = "The memory-only auth-code control requires exactly one replica during its temporary window."
    }
  }
  depends_on = [azurerm_role_assignment.runtime_pull, azurerm_role_assignment.runtime_secret, azurerm_role_assignment.runtime_jobs, azurerm_network_security_perimeter_association.vault, azurerm_network_security_perimeter_association.jobs, azurerm_network_security_perimeter_access_rule.subscription]
}
