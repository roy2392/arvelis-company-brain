output "workspace_id" { value = data.fabric_workspace.existing.id }
output "shared_capacity_id" { value = data.fabric_workspace.existing.capacity_id }
output "landing_lakehouse_id" { value = try(fabric_lakehouse.snowflake[0].id, null) }
output "engineering_lakehouse_id" { value = fabric_lakehouse.engineering.id }
output "ontology_id" { value = fabric_ontology.engineering.id }
output "data_agent_id" { value = fabric_data_agent.engineering.id }
output "snowflake_pipeline_id" { value = try(fabric_data_pipeline.snowflake[0].id, null) }
