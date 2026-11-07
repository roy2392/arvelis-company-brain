mock_provider "azurerm" {}

variables {
  subscription_id             = "00000000-0000-0000-0000-000000000001"
  tenant_id                   = "00000000-0000-0000-0000-000000000002"
  operator_object_id          = "00000000-0000-0000-0000-000000000003"
  enable_service              = true
  image                       = "example.azurecr.io/brain@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  entra_client_id             = "00000000-0000-0000-0000-000000000004"
  allowed_client_ids          = ["00000000-0000-0000-0000-000000000005"]
  fabric_workspace_id         = "00000000-0000-0000-0000-000000000006"
  fabric_ontology_id          = "00000000-0000-0000-0000-000000000007"
  fabric_agent_id             = "00000000-0000-0000-0000-000000000008"
  fabric_landing_lakehouse_id = "00000000-0000-0000-0000-000000000009"
  fabric_agent_tool_name      = "DataAgent_OfflineControl"
}

run "auth_code_control_is_off_by_default" {
  command = plan
  assert {
    condition     = local.environment.MCP_ONTOLOGY_AUTH_CODE_DIAGNOSTIC_UNTIL == "0" && local.environment.MCP_ONTOLOGY_AUTH_CODE_TRUST_ACA_INGRESS == "false" && local.environment.MCP_DIAGNOSTIC_OPERATOR_ID == ""
    error_message = "Normal deployment must not expose an auth-code diagnostic window or trust forwarded headers for it."
  }
}

run "temporary_control_reuses_existing_credential_and_operator" {
  command = plan
  variables {
    # Deliberately expired fixture: verifies wiring without enabling a live flow.
    ontology_auth_code_diagnostic_until  = 1
    ontology_auth_code_trust_aca_ingress = true
    max_replicas                         = 1
  }
  assert {
    condition     = local.environment.MCP_ONTOLOGY_AUTH_CODE_DIAGNOSTIC_UNTIL == "1" && local.environment.MCP_ONTOLOGY_AUTH_CODE_TRUST_ACA_INGRESS == "true" && local.environment.MCP_DIAGNOSTIC_OPERATOR_ID == var.operator_object_id
    error_message = "The explicit window must bind to the existing operator and reviewed ACA ingress mode."
  }
  assert {
    condition     = azurerm_container_app.mcp[0].template[0].min_replicas == 1 && azurerm_container_app.mcp[0].template[0].max_replicas == 1 && !azurerm_container_app.mcp[0].ingress[0].allow_insecure_connections
    error_message = "The control must retain HTTPS-only ingress and exactly one replica."
  }
  assert {
    condition     = one([for env in azurerm_container_app.mcp[0].template[0].container[0].env : env if env.name == "ENTRA_CLIENT_SECRET"]).secret_name == "obo-client-secret"
    error_message = "Reuse the existing secret reference; do not introduce a credential value."
  }
}

run "memory_only_control_rejects_multiple_replicas" {
  command = plan
  variables {
    ontology_auth_code_diagnostic_until = 1
  }
  expect_failures = [azurerm_container_app.mcp[0]]
}
