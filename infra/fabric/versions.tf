terraform {
  backend "local" {}
  required_version = ">= 1.7.0, < 2.0.0"
  required_providers {
    fabric = {
      source  = "microsoft/fabric"
      version = "1.14.0"
    }
  }
}
provider "fabric" {
  tenant_id = var.tenant_id
  preview   = true
  # Uses the existing Azure CLI session locally. FABRIC_* environment variables
  # can select service principal / workload identity in an automated environment.
}
