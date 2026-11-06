output "resource_group_name" { value = azurerm_resource_group.mcp.name }
output "container_app_name" { value = var.container_app_name }
output "mcp_url" { value = local.mcp_url }
output "registry_name" { value = azurerm_container_registry.mcp.name }
output "registry_login_server" { value = azurerm_container_registry.mcp.login_server }
output "key_vault_name" { value = azurerm_key_vault.mcp.name }
output "key_vault_uri" { value = azurerm_key_vault.mcp.vault_uri }
output "runtime_identity_id" { value = azurerm_user_assigned_identity.runtime.id }
output "runtime_identity_client_id" { value = azurerm_user_assigned_identity.runtime.client_id }
output "storage_account_name" { value = azurerm_storage_account.jobs.name }
output "storage_account_url" { value = azurerm_storage_account.jobs.primary_blob_endpoint }
output "storage_container" { value = azurerm_storage_container.jobs.name }
output "log_analytics_workspace_id" { value = azurerm_log_analytics_workspace.mcp.id }
output "service_deployed" { value = var.enable_service }
output "network_security_perimeter_id" { value = azurerm_network_security_perimeter.mcp.id }
output "network_boundary" {
  value = {
    vault_and_storage_public_access       = "Disabled"
    vault_and_storage_access_mode         = "Enforced"
    allowed_managed_identity_subscription = var.subscription_id
    log_analytics_access_mode             = "Learning (Transition); existing ingestion/query access retained"
    operator_ip_rules                     = []
  }
}
output "latest_revision_name" { value = try(azurerm_container_app.mcp[0].latest_revision_name, null) }
