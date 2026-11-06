variable "enable_github_deployment" {
  type        = bool
  default     = false
  description = "Explicitly opt into a separate GitHub OIDC deployment identity; only after the private repository and production environment protections are verified."
  validation {
    condition     = !var.enable_github_deployment || var.enable_service
    error_message = "GitHub deployment access can be enabled only in a reviewed service-phase plan, never during foundation bootstrap."
  }
}

variable "github_repository" {
  type        = string
  default     = "roy2392/arvelis-company-brain"
  description = "Exact private owner/repository allowed to deploy; the helper verifies visibility and environment protections before planning/applying trust."
  validation {
    condition     = can(regex("^[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9][A-Za-z0-9_.-]*$", var.github_repository))
    error_message = "Use an exact owner/repository without wildcards."
  }
}

variable "github_environment" {
  type    = string
  default = "production"
  validation {
    condition     = var.github_environment == "production"
    error_message = "This deployment trust is restricted to the protected production environment."
  }
}

resource "azurerm_user_assigned_identity" "github" {
  count               = var.enable_github_deployment ? 1 : 0
  name                = "${var.container_app_name}-github-deploy"
  resource_group_name = azurerm_resource_group.mcp.name
  location            = azurerm_resource_group.mcp.location
  tags                = var.tags
}

resource "azurerm_federated_identity_credential" "github" {
  count                     = var.enable_github_deployment ? 1 : 0
  name                      = "github-${var.github_environment}"
  user_assigned_identity_id = azurerm_user_assigned_identity.github[0].id
  audience                  = ["api://AzureADTokenExchange"]
  issuer                    = "https://token.actions.githubusercontent.com"
  subject                   = "repo:${var.github_repository}:environment:${var.github_environment}"
}

resource "azurerm_role_assignment" "github_deployment" {
  count                = var.enable_github_deployment ? 1 : 0
  scope                = azurerm_resource_group.mcp.id
  role_definition_name = "Contributor"
  principal_id         = azurerm_user_assigned_identity.github[0].principal_id
}

resource "azurerm_role_assignment" "github_push" {
  count                = var.enable_github_deployment ? 1 : 0
  scope                = azurerm_container_registry.mcp.id
  role_definition_name = "AcrPush"
  principal_id         = azurerm_user_assigned_identity.github[0].principal_id
}

output "github_deployment_client_id" { value = try(azurerm_user_assigned_identity.github[0].client_id, null) }
output "github_deployment_tenant_id" { value = var.enable_github_deployment ? var.tenant_id : null }
output "github_deployment_subscription_id" { value = var.enable_github_deployment ? var.subscription_id : null }
output "github_federated_subject" { value = try(azurerm_federated_identity_credential.github[0].subject, null) }
