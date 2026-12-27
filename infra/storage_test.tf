# TEMPORARY onboarding smoke test. Proves the CI service account can create and delete Cloud Storage
# resources through the plan -> apply loop. Remove this file (and run apply again) once proven.
resource "google_storage_bucket" "smoke_test" {
  #checkov:skip=CKV_GCP_62:Temporary smoke-test bucket, no data; access logging adds nothing.
  #checkov:skip=CKV_GCP_78:Temporary smoke-test bucket, no data; versioning adds nothing.
  project                     = var.project_id
  name                        = "${var.project_id}-onboarding-smoke-test"
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = true
}

output "smoke_test_bucket" {
  value       = google_storage_bucket.smoke_test.name
  description = "The smoke-test bucket. Its existence proves plan and apply work end to end."
}
