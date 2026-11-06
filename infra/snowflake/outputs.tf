output "source_database" { value = snowflake_database.demo.name }
output "source_schema" { value = snowflake_schema.demo.name }
output "source_table_names" { value = sort(keys(snowflake_table.source)) }
output "reader_user" { value = snowflake_service_user.reader.name }
output "reader_role" { value = snowflake_account_role.reader.name }
output "existing_warehouse" { value = var.warehouse_name }
