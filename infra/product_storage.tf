data "google_storage_bucket" "product_data" {
  name = var.product_bucket_name
}

resource "google_storage_managed_folder" "product_data" {
  for_each = toset(["ecr/", "bom/", "cad/", "reference/", "knowledge/", "reports/"])

  bucket = data.google_storage_bucket.product_data.name
  name   = each.value

  lifecycle {
    prevent_destroy = true
  }
}

resource "google_storage_bucket_iam_member" "runtime_product_data" {
  bucket = data.google_storage_bucket.product_data.name
  role   = "roles/storage.objectUser"
  member = "serviceAccount:${google_service_account.runtime.email}"
}
