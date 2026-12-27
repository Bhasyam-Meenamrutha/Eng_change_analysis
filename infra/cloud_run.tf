resource "google_artifact_registry_repository" "repo" {
  project       = var.project_id
  location      = var.region
  repository_id = "${var.prefix}-repo"
  format        = "DOCKER"
}

resource "google_service_account" "runtime" {
  project    = var.project_id
  account_id = "${var.prefix}-run"
}

resource "google_service_account_iam_member" "runtime_user" {
  service_account_id = google_service_account.runtime.name
  role               = "roles/iam.serviceAccountUser"
  member             = "serviceAccount:${var.ci_sa_email}"
}

resource "google_cloud_run_v2_service" "backend" {
  project             = var.project_id
  location            = var.region
  name                = "${var.application_name}-backend"
  deletion_protection = false

  template {
    service_account = google_service_account.runtime.email

    vpc_access {
      egress = "PRIVATE_RANGES_ONLY"
      network_interfaces {
        network    = local.network_id
        subnetwork = local.subnetwork_id
      }
    }

    scaling {
      max_instance_count = 1
    }

    containers {
      image = var.backend_image

      ports {
        container_port = 8080
      }

      env {
        name  = "APP_ENV"
        value = "development"
      }
      env {
        name  = "LOG_LEVEL"
        value = "INFO"
      }
      env {
        name  = "DB_HOST"
        value = google_sql_database_instance.app.private_ip_address
      }
      env {
        name  = "DB_PORT"
        value = "5432"
      }
      env {
        name  = "DB_NAME"
        value = google_sql_database.app.name
      }
      env {
        name  = "DB_USER"
        value = google_sql_user.postgres.name
      }
      env {
        name  = "DB_PASSWORD"
        value = var.postgres_password
      }
      env {
        name  = "AUTH_ACCOUNT_SECRET_VERSION"
        value = "projects/${var.project_id}/secrets/${google_secret_manager_secret.accounts.secret_id}/versions/latest"
      }
      env {
        name = "AUTH_SESSION_SECRET"
        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.session.secret_id
            version = "latest"
          }
        }
      }
      env {
        name  = "AUTH_ALLOWED_ORIGIN"
        value = var.frontend_origin
      }
      env {
        name  = "AUTH_SECRET_CACHE_TTL_SECONDS"
        value = "300"
      }
      env {
        name  = "AUTH_SESSION_TTL_SECONDS"
        value = "28800"
      }
      env {
        name  = "GOOGLE_GENAI_USE_VERTEXAI"
        value = "TRUE"
      }
      env {
        name  = "GOOGLE_CLOUD_PROJECT"
        value = var.project_id
      }
      env {
        name  = "GOOGLE_CLOUD_LOCATION"
        value = "global"
      }
      env {
        name  = "VERTEX_AI_LOCATION"
        value = "global"
      }
      env {
        name  = "VERTEX_AI_MODEL"
        value = "gemini-3-flash-preview"
      }
      env {
        name  = "RAG_GENERATION_MODEL"
        value = "gemini-3-flash-preview"
      }
      env {
        name  = "GCS_BUCKET"
        value = data.google_storage_bucket.product_data.name
      }
    }
  }

  depends_on = [
    google_service_account_iam_member.runtime_user,
    google_sql_user.postgres,
    google_secret_manager_secret_iam_member.accounts_accessor,
    google_secret_manager_secret_iam_member.session_accessor,
    google_storage_bucket_iam_member.runtime_product_data,
  ]
}

resource "google_cloud_run_v2_job" "migrate" {
  project             = var.project_id
  location            = var.region
  name                = "${var.application_name}-migrate"
  deletion_protection = false

  template {
    template {
      service_account = google_service_account.runtime.email

      vpc_access {
        egress = "PRIVATE_RANGES_ONLY"
        network_interfaces {
          network    = local.network_id
          subnetwork = local.subnetwork_id
        }
      }

      max_retries = 0
      timeout     = "600s"

      containers {
        image   = var.backend_image
        command = ["alembic"]
        args    = ["upgrade", "heads"]

        env {
          name  = "APP_ENV"
          value = "development"
        }
        env {
          name  = "LOG_LEVEL"
          value = "INFO"
        }
        env {
          name  = "DB_HOST"
          value = google_sql_database_instance.app.private_ip_address
        }
        env {
          name  = "DB_PORT"
          value = "5432"
        }
        env {
          name  = "DB_NAME"
          value = google_sql_database.app.name
        }
        env {
          name  = "DB_USER"
          value = google_sql_user.postgres.name
        }
        env {
          name  = "DB_PASSWORD"
          value = var.postgres_password
        }
        env {
          name  = "AUTH_ACCOUNT_SECRET_VERSION"
          value = "projects/${var.project_id}/secrets/${google_secret_manager_secret.accounts.secret_id}/versions/latest"
        }
        env {
          name  = "AUTH_ALLOWED_ORIGIN"
          value = var.frontend_origin
        }
      }
    }
  }

  depends_on = [
    google_service_account_iam_member.runtime_user,
    google_sql_user.postgres,
    google_secret_manager_secret_iam_member.accounts_accessor,
  ]
}

resource "google_cloud_run_v2_service" "frontend" {
  project             = var.project_id
  location            = var.region
  name                = "${var.application_name}-frontend"
  deletion_protection = false

  template {
    service_account = google_service_account.runtime.email

    scaling {
      max_instance_count = 1
    }

    containers {
      image = var.frontend_image

      ports {
        container_port = 8080
      }

      env {
        name  = "BACKEND_ORIGIN"
        value = google_cloud_run_v2_service.backend.uri
      }
    }
  }

  depends_on = [
    google_service_account_iam_member.runtime_user,
    google_cloud_run_v2_service.backend,
  ]
}

resource "google_cloud_run_v2_service_iam_member" "backend_public" {
  project  = var.project_id
  location = var.region
  name     = google_cloud_run_v2_service.backend.name
  role     = "roles/run.invoker"
  member   = "allUsers"
}

resource "google_cloud_run_v2_service_iam_member" "frontend_public" {
  project  = var.project_id
  location = var.region
  name     = google_cloud_run_v2_service.frontend.name
  role     = "roles/run.invoker"
  member   = "allUsers"
}
