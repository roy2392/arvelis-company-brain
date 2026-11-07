mock_provider "azurerm" {}

variables {
  subscription_id        = "00000000-0000-0000-0000-000000000001"
  tenant_id              = "00000000-0000-0000-0000-000000000002"
  operator_object_id     = "00000000-0000-0000-0000-000000000003"
  fabric_agent_tool_name = "DataAgent_ClientEngineeringAgent"
}

run "service_requires_explicit_agent_tool_binding" {
  command = plan
  variables {
    enable_service              = true
    fabric_agent_tool_name      = ""
    image                       = "example.azurecr.io/brain@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    entra_client_id             = "00000000-0000-0000-0000-000000000004"
    allowed_client_ids          = ["00000000-0000-0000-0000-000000000005"]
    fabric_workspace_id         = "00000000-0000-0000-0000-000000000006"
    fabric_ontology_id          = "00000000-0000-0000-0000-000000000007"
    fabric_agent_id             = "00000000-0000-0000-0000-000000000008"
    fabric_landing_lakehouse_id = "00000000-0000-0000-0000-000000000009"
  }
  expect_failures = [var.fabric_agent_tool_name]
}

run "foundation_has_no_app_or_credential_values" {
  command = plan
  assert {
    condition     = azurerm_container_app_environment.mcp.logs_destination == "log-analytics"
    error_message = "An explicit Log Analytics destination is required when a workspace is configured."
  }
  assert {
    condition     = length(azurerm_container_app.mcp) == 0
    error_message = "Foundation must be safe to apply before credentials and image exist."
  }
  assert {
    condition     = length(azurerm_user_assigned_identity.github) == 0 && length(azurerm_federated_identity_credential.github) == 0 && !can(local.runtime_config.response_provenance)
    error_message = "GitHub deployment access and demo provenance must remain disabled unless explicitly selected."
  }
  assert {
    condition     = !azurerm_storage_account.jobs.shared_access_key_enabled && !azurerm_storage_account.jobs.allow_nested_items_to_be_public && azurerm_storage_container.jobs.container_access_type == "private"
    error_message = "Job storage must use Entra RBAC and prohibit public blobs/shared keys."
  }
  assert {
    condition     = azurerm_key_vault.mcp.purge_protection_enabled && azurerm_key_vault.mcp.rbac_authorization_enabled
    error_message = "Credential vault must use RBAC and purge protection."
  }
  assert {
    condition     = !azurerm_container_registry.mcp.admin_enabled
    error_message = "Container registry must use managed identity, not a shared admin password."
  }
  assert {
    condition     = !azurerm_key_vault.mcp.public_network_access_enabled && azurerm_storage_account.jobs.public_network_access == "Disabled" && azurerm_network_security_perimeter_association.vault.access_mode == "Enforced" && azurerm_network_security_perimeter_association.jobs.access_mode == "Enforced"
    error_message = "Key Vault and Blob must retain disabled public access and strictly enforced perimeter associations."
  }
  assert {
    condition     = azurerm_network_security_perimeter_access_rule.subscription.direction == "Inbound" && toset(azurerm_network_security_perimeter_access_rule.subscription.subscription_ids) == toset(["/subscriptions/${var.subscription_id}"]) && length(coalesce(azurerm_network_security_perimeter_access_rule.subscription.address_prefixes, [])) == 0 && length(coalesce(azurerm_network_security_perimeter_access_rule.subscription.service_tags, [])) == 0
    error_message = "Only this subscription's managed identities may pass the perimeter rule; no operator IP or trusted-service bypass."
  }
  assert {
    condition     = azurerm_network_security_perimeter_association.logs.access_mode == "Learning" && one(azurerm_monitor_diagnostic_setting.perimeter.enabled_log).category_group == "allLogs"
    error_message = "Log Analytics must remain explicitly in Transition mode and receive perimeter access logs."
  }
}

run "service_is_pinned_authenticated_and_https_only" {
  command = plan
  variables {
    enable_service              = true
    image                       = "example.azurecr.io/brain@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    entra_client_id             = "00000000-0000-0000-0000-000000000004"
    allowed_client_ids          = ["00000000-0000-0000-0000-000000000005"]
    fabric_workspace_id         = "00000000-0000-0000-0000-000000000006"
    fabric_ontology_id          = "00000000-0000-0000-0000-000000000007"
    fabric_agent_id             = "00000000-0000-0000-0000-000000000008"
    fabric_landing_lakehouse_id = "00000000-0000-0000-0000-000000000009"
  }
  assert {
    condition     = !azurerm_container_app.mcp[0].ingress[0].allow_insecure_connections && azurerm_container_app.mcp[0].ingress[0].target_port == 8000
    error_message = "MCP must be exposed only through HTTPS on the application port."
  }
  assert {
    condition     = azurerm_container_app.mcp[0].template[0].min_replicas == 1 && azurerm_container_app.mcp[0].template[0].max_replicas == 2
    error_message = "Keep a warm replica and the reviewed maximum scale."
  }
  assert {
    condition     = one([for env in azurerm_container_app.mcp[0].template[0].container[0].env : env if env.name == "ENTRA_CLIENT_SECRET"]).secret_name == "obo-client-secret"
    error_message = "The OBO credential must come from a Key Vault reference."
  }
  assert {
    condition     = azurerm_container_app.mcp[0].template[0].termination_grace_period_seconds == 600 && azurerm_container_app.mcp[0].template[0].cooldown_period_in_seconds == 600 && one([for env in azurerm_container_app.mcp[0].template[0].container[0].env : env if env.name == "MCP_QUERY_TIMEOUT_SECONDS"]).value == "480"
    error_message = "Query timeout and scale/shutdown windows must allow in-flight jobs to drain."
  }
  assert {
    condition     = jsondecode(one([for env in azurerm_container_app.mcp[0].template[0].container[0].env : env if env.name == "ARVELIS_CONFIG_JSON"]).value) == local.runtime_config && local.runtime_config.workspace_id == var.fabric_workspace_id && local.runtime_config.ontology_id == var.fabric_ontology_id && local.runtime_config.agent_id == var.fabric_agent_id && local.runtime_config.snowflake_landing_lakehouse_id == var.fabric_landing_lakehouse_id && !can(local.runtime_config.response_provenance)
    error_message = "Runtime provenance must be generated from actual deployment IDs with demo labeling off by default."
  }
}

run "demo_provenance_is_explicit_and_bound_to_current_ids" {
  command = plan
  variables {
    demo_provenance_enabled     = true
    fabric_workspace_id         = "00000000-0000-0000-0000-000000000006"
    fabric_agent_id             = "00000000-0000-0000-0000-000000000008"
    fabric_landing_lakehouse_id = "00000000-0000-0000-0000-000000000009"
  }
  assert {
    condition     = local.runtime_config.response_provenance.profile == "arvelis-synthetic-snowflake-v1" && local.runtime_config.response_provenance.tenant_id == var.tenant_id && local.runtime_config.response_provenance.workspace_id == var.fabric_workspace_id && local.runtime_config.response_provenance.agent_id == var.fabric_agent_id && local.runtime_config.response_provenance.snowflake_landing_lakehouse_id == var.fabric_landing_lakehouse_id
    error_message = "Demo provenance must bind exactly to this deployment's tenant, workspace, agent and landing lakehouse."
  }
}

run "github_trust_cannot_be_created_during_foundation" {
  command = plan
  variables { enable_github_deployment = true }
  expect_failures = [var.enable_github_deployment]
}

run "shutdown_budget_rejects_excessive_query_timeout" {
  command = plan
  variables { query_timeout_seconds = 501 }
  expect_failures = [var.query_timeout_seconds]
}

run "github_trust_is_exact_and_roles_are_scoped" {
  command = plan
  variables {
    enable_service              = true
    enable_github_deployment    = true
    image                       = "example.azurecr.io/brain@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    entra_client_id             = "00000000-0000-0000-0000-000000000004"
    allowed_client_ids          = ["00000000-0000-0000-0000-000000000005"]
    fabric_workspace_id         = "00000000-0000-0000-0000-000000000006"
    fabric_ontology_id          = "00000000-0000-0000-0000-000000000007"
    fabric_agent_id             = "00000000-0000-0000-0000-000000000008"
    fabric_landing_lakehouse_id = "00000000-0000-0000-0000-000000000009"
  }
  override_resource {
    target          = azurerm_resource_group.mcp
    override_during = plan
    values          = { id = "/subscriptions/00000000-0000-0000-0000-000000000001/resourceGroups/rg-arvelis-brain-prod-westus" }
  }
  override_resource {
    target          = azurerm_container_registry.mcp
    override_during = plan
    values          = { id = "/subscriptions/00000000-0000-0000-0000-000000000001/resourceGroups/rg-arvelis-brain-prod-westus/providers/Microsoft.ContainerRegistry/registries/example" }
  }
  assert {
    condition     = azurerm_federated_identity_credential.github[0].subject == "repo:roy2392/arvelis-company-brain:environment:production" && azurerm_federated_identity_credential.github[0].issuer == "https://token.actions.githubusercontent.com" && toset(azurerm_federated_identity_credential.github[0].audience) == toset(["api://AzureADTokenExchange"])
    error_message = "OIDC must trust only the exact reviewed repository and production environment."
  }
  assert {
    condition     = azurerm_role_assignment.github_deployment[0].scope == azurerm_resource_group.mcp.id && azurerm_role_assignment.github_deployment[0].role_definition_name == "Contributor" && azurerm_role_assignment.github_push[0].scope == azurerm_container_registry.mcp.id && azurerm_role_assignment.github_push[0].role_definition_name == "AcrPush"
    error_message = "GitHub must receive deployment rights only on this resource group and image push rights only on this registry."
  }
}
