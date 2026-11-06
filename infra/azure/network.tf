# Public data-plane access stays disabled. Enforced perimeter rules allow
# managed identities from this subscription at the network layer; exact vault
# and container RBAC still decide which identity may access the data.
resource "azurerm_network_security_perimeter" "mcp" {
  name                = "${var.container_app_name}-perimeter"
  resource_group_name = azurerm_resource_group.mcp.name
  location            = azurerm_resource_group.mcp.location
  tags                = var.tags
}

resource "azurerm_network_security_perimeter_profile" "runtime" {
  name                          = "runtime"
  network_security_perimeter_id = azurerm_network_security_perimeter.mcp.id
}

resource "azurerm_network_security_perimeter_access_rule" "subscription" {
  name                                  = "managed-identities-in-subscription"
  network_security_perimeter_profile_id = azurerm_network_security_perimeter_profile.runtime.id
  direction                             = "Inbound"
  subscription_ids                      = ["/subscriptions/${var.subscription_id}"]
}

resource "azurerm_network_security_perimeter_association" "vault" {
  name                                  = "credential-vault"
  network_security_perimeter_profile_id = azurerm_network_security_perimeter_profile.runtime.id
  resource_id                           = azurerm_key_vault.mcp.id
  access_mode                           = "Enforced"
  # Keep the audit destination reachable before enforcing the source.
  depends_on = [azurerm_network_security_perimeter_association.logs]
}

resource "azurerm_network_security_perimeter_association" "jobs" {
  name                                  = "job-storage"
  network_security_perimeter_profile_id = azurerm_network_security_perimeter_profile.runtime.id
  resource_id                           = azurerm_storage_account.jobs.id
  access_mode                           = "Enforced"
}

# Log destinations must be in the same perimeter. This workspace is deliberately
# NOT enforced: Learning (called Transition in Microsoft docs) preserves its
# existing ingestion/query access for ACA logs and operator diagnostics. KV and
# Blob never inherit this fallback; their separate associations stay Enforced.
resource "azurerm_network_security_perimeter_association" "logs" {
  name                                  = "logs-transition"
  network_security_perimeter_profile_id = azurerm_network_security_perimeter_profile.runtime.id
  resource_id                           = azurerm_log_analytics_workspace.mcp.id
  access_mode                           = "Learning"
}

resource "azurerm_monitor_diagnostic_setting" "perimeter" {
  name                       = "perimeter-access"
  target_resource_id         = azurerm_network_security_perimeter.mcp.id
  log_analytics_workspace_id = azurerm_log_analytics_workspace.mcp.id
  enabled_log { category_group = "allLogs" }
  depends_on = [azurerm_network_security_perimeter_association.logs]
}
