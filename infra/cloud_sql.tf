locals {
  network_id    = "projects/${var.network_project_id}/global/networks/${var.network_name}"
  subnetwork_id = "projects/${var.network_project_id}/regions/${var.region}/subnetworks/miraclesoft-gcp-sbx002-mss-ford-forge-001-us-central1"
}

resource "google_compute_global_address" "psa" {
  count         = var.create_psa_connection ? 1 : 0
  project       = var.network_project_id
  name          = "${var.prefix}-psa"
  purpose       = "VPC_PEERING"
  address_type  = "INTERNAL"
  address       = split("/", var.psa_cidr)[0]
  prefix_length = tonumber(split("/", var.psa_cidr)[1])
  network       = local.network_id

  lifecycle {
    prevent_destroy = true
  }
}

resource "google_service_networking_connection" "psa" {
  count                   = var.create_psa_connection ? 1 : 0
  network                 = local.network_id
  service                 = "servicenetworking.googleapis.com"
  reserved_peering_ranges = [google_compute_global_address.psa[0].name]

  lifecycle {
    prevent_destroy = true
  }
}

resource "google_sql_database_instance" "app" {
  project             = var.project_id
  name                = "${var.prefix}-postgres"
  region              = var.region
  database_version    = "POSTGRES_16"
  deletion_protection = true

  settings {
    edition           = "ENTERPRISE"
    tier              = var.database_tier
    availability_type = "ZONAL"
    disk_autoresize   = true
    disk_size         = 10
    disk_type         = "PD_SSD"

    backup_configuration {
      enabled                        = true
      point_in_time_recovery_enabled = true
    }

    ip_configuration {
      ipv4_enabled    = false
      private_network = local.network_id
    }
  }

  depends_on = [google_service_networking_connection.psa]

  lifecycle {
    prevent_destroy = true
  }
}

resource "google_sql_database" "app" {
  project  = var.project_id
  name     = "ford_forge"
  instance = google_sql_database_instance.app.name

  lifecycle {
    prevent_destroy = true
  }
}

resource "google_sql_user" "postgres" {
  project  = var.project_id
  name     = "postgres"
  instance = google_sql_database_instance.app.name

  password_wo         = var.postgres_password
  password_wo_version = var.postgres_password_version
}
