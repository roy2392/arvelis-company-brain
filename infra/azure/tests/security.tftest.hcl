mock_provider "azurerm" {}

variables {
  subscription_id    = "00000000-0000-0000-0000-000000000001"
  tenant_id          = "00000000-0000-0000-0000-000000000002"
  operator_object_id = "00000000-0000-0000-0000-000000000003"
}

run "foundation_has_no_app_or_credential_values" {
  command = plan
  assert {
    condition     = length(azurerm_container_app.mcp) == 0
    error_message = "Foundation must be safe to apply before credentials and image exist."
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
}

run "service_is_pinned_authenticated_and_https_only" {
  command = plan
  variables {
    enable_service      = true
    image               = "example.azurecr.io/brain@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    entra_client_id     = "00000000-0000-0000-0000-000000000004"
    allowed_client_ids  = ["00000000-0000-0000-0000-000000000005"]
    fabric_workspace_id = "00000000-0000-0000-0000-000000000006"
    fabric_ontology_id  = "00000000-0000-0000-0000-000000000007"
    fabric_agent_id     = "00000000-0000-0000-0000-000000000008"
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
}
