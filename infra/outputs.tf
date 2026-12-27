# Outputs shown at the end of every apply, such as service URLs. Add them as the team adds resources.

output "backend_service_url" {
  description = "Public URL of the Ford Forge backend service."
  value       = google_cloud_run_v2_service.backend.uri
}

output "frontend_service_url" {
  description = "Public URL of the Ford Forge frontend service."
  value       = google_cloud_run_v2_service.frontend.uri
}

output "migrate_job_name" {
  description = "Cloud Run Job name for running Alembic database migrations."
  value       = google_cloud_run_v2_job.migrate.name
}
