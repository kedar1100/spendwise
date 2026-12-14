output "service_url" {
  description = "Public URL of the deployed SpendWise web service."
  value       = render_web_service.app.url
}

output "service_id" {
  description = "Render service ID. Store it as the RENDER_SERVICE_ID GitHub secret for optional deploy polling."
  value       = render_web_service.app.id
}

output "database_id" {
  description = "Render Postgres instance ID."
  value       = render_postgres.db.id
}

output "database_internal_url" {
  description = "Private connection string used by the Render web service."
  value       = render_postgres.db.connection_info.internal_connection_string
  sensitive   = true
}

output "deploy_hook_next_step" {
  description = "Render does not expose deploy hook URLs through Terraform yet."
  value       = "Open the Render dashboard > ${var.service_name} > Settings > Deploy Hook, then store the URL as the RENDER_DEPLOY_HOOK_URL GitHub secret."
}
