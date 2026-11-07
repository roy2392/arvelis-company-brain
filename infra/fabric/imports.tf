import {
  for_each = var.manage_landing_lakehouse && var.existing_landing_lakehouse_id != null ? toset([var.existing_landing_lakehouse_id]) : toset([])
  to       = fabric_lakehouse.snowflake[0]
  id       = "${var.workspace_id}/${each.value}"
}
import {
  to = fabric_lakehouse.engineering
  id = "${var.workspace_id}/${var.existing_engineering_lakehouse_id}"
}
import {
  to = fabric_ontology.engineering
  id = "${var.workspace_id}/${var.existing_ontology_id}"
}
import {
  to = fabric_data_agent.engineering
  id = "${var.workspace_id}/${var.existing_data_agent_id}"
}
import {
  for_each = var.manage_snowflake_pipeline && var.existing_snowflake_pipeline_id != null ? toset([var.existing_snowflake_pipeline_id]) : toset([])
  to       = fabric_data_pipeline.snowflake[0]
  id       = "${var.workspace_id}/${each.value}"
}
