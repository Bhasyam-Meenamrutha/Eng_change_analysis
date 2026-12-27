resource "google_secret_manager_secret" "username" {
  project   = var.project_id
  secret_id = "${var.prefix}-username"

  replication {
    auto {}
  }
}

resource "google_secret_manager_secret" "password" {
  project   = var.project_id
  secret_id = "${var.prefix}-password-hash"

  replication {
    auto {}
  }
}

resource "google_secret_manager_secret" "session" {
  project   = var.project_id
  secret_id = "${var.prefix}-session-key"

  replication {
    auto {}
  }
}

resource "google_secret_manager_secret" "accounts" {
  project   = var.project_id
  secret_id = "${var.prefix}-accounts"

  replication {
    auto {}
  }
}

resource "google_secret_manager_secret_iam_member" "username_accessor" {
  secret_id = google_secret_manager_secret.username.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.runtime.email}"
}

resource "google_secret_manager_secret_iam_member" "password_accessor" {
  secret_id = google_secret_manager_secret.password.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.runtime.email}"
}

resource "google_secret_manager_secret_iam_member" "session_accessor" {
  secret_id = google_secret_manager_secret.session.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.runtime.email}"
}

resource "google_secret_manager_secret_iam_member" "accounts_accessor" {
  secret_id = google_secret_manager_secret.accounts.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.runtime.email}"
}

resource "google_project_iam_member" "runtime_aiplatform_user" {
  project = var.project_id
  role    = "roles/aiplatform.user"
  member  = "serviceAccount:${google_service_account.runtime.email}"
}

resource "google_project_iam_member" "runtime_bigquery_job_user" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${google_service_account.runtime.email}"
}

resource "google_bigquery_dataset" "chat" {
  project    = var.project_id
  dataset_id = "${replace(var.prefix, "-", "_")}_chat"
  location   = var.region
}

resource "google_bigquery_table" "messages" {
  project             = var.project_id
  dataset_id          = google_bigquery_dataset.chat.dataset_id
  table_id            = "messages"
  deletion_protection = false

  schema = jsonencode([
    { name = "created_at", type = "TIMESTAMP" },
    { name = "username", type = "STRING" },
    { name = "question", type = "STRING" },
    { name = "answer", type = "STRING" },
    { name = "conversation_id", type = "STRING", mode = "NULLABLE" },
    { name = "session_id", type = "STRING", mode = "NULLABLE" },
  ])
}

resource "google_bigquery_dataset_iam_member" "runtime_editor" {
  project    = var.project_id
  dataset_id = google_bigquery_dataset.chat.dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = "serviceAccount:${google_service_account.runtime.email}"
}
