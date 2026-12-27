variable "project_id" {
  type        = string
  description = "The team's GCP project, assigned by CloudOps. Set by the TF_VAR_project_id CI/CD variable; not committed."
}

variable "region" {
  type        = string
  default     = "us-central1"
  description = "Region for regional resources."
}

variable "prefix" {
  type        = string
  default     = "tarun"
  description = "Prefix for existing infrastructure-owned resources."
}

variable "application_name" {
  type        = string
  default     = "engineering-change-analysis"
  description = "Product-oriented prefix for Cloud Run services and application resources."
}

variable "ci_sa_email" {
  type        = string
  description = "Email of the CI service account."
}

variable "backend_image" {
  type        = string
  description = "Backend container image deployed to Cloud Run."
}

variable "frontend_image" {
  type        = string
  description = "Frontend container image deployed to Cloud Run."
}

variable "username_secret_version" {
  type        = string
  default     = null
  description = "Legacy username secret version retained for existing state."

  validation {
    condition     = var.username_secret_version == null ? true : can(regex("^[1-9][0-9]*$", var.username_secret_version))
    error_message = "username_secret_version must be null or a numbered secret version."
  }
}

variable "password_secret_version" {
  type        = string
  default     = "latest"
  description = "Legacy password hash secret version retained for existing state."

  validation {
    condition     = var.password_secret_version == "latest" || can(regex("^[1-9][0-9]*$", var.password_secret_version))
    error_message = "password_secret_version must be latest or a numbered secret version."
  }
}

variable "frontend_origin" {
  type        = string
  default     = "https://engineering-change-analysis-frontend.invalid"
  description = "Public frontend HTTPS origin used for backend same-origin checks."

  validation {
    condition     = can(regex("^https://[^/]+$", var.frontend_origin))
    error_message = "frontend_origin must be an HTTPS origin without a trailing path."
  }
}

variable "postgres_password" {
  description = "Password for the existing PostgreSQL postgres user."
  type        = string
  sensitive   = true
}

variable "postgres_password_version" {
  description = "Increment when rotating the PostgreSQL password."
  type        = number
  default     = 1
}

variable "network_project_id" {
  type        = string
  default     = "cloud-admin-sbx"
  description = "Shared VPC host project hosting the existing network and subnet."
}

variable "network_name" {
  type        = string
  description = "Name of the existing VPC in network_project_id."
}

variable "create_psa_connection" {
  type        = bool
  description = "True only if this VPC has no existing Service Networking connection and CloudOps approved creating one."
}

variable "psa_cidr" {
  type        = string
  default     = null
  description = "CloudOps-approved, non-overlapping IPv4 CIDR of /24 or larger for a new PSA connection; null when reusing one."

  validation {
    condition = var.create_psa_connection ? try(
      can(cidrnetmask(var.psa_cidr)) &&
      tonumber(split("/", var.psa_cidr)[1]) <= 24 &&
      cidrhost(var.psa_cidr, 0) == split("/", var.psa_cidr)[0] &&
      cidrhost(var.psa_cidr, 0) != cidrhost("10.30.20.192/${split("/", var.psa_cidr)[1]}", 0),
      false
    ) : var.psa_cidr == null
    error_message = "For new PSA, set a canonical IPv4 CIDR of /24 or larger that does not overlap 10.30.20.192/26; otherwise leave it null."
  }
}

variable "database_tier" {
  type        = string
  description = "Cloud SQL PostgreSQL tier approved for this environment."
}

variable "product_bucket_name" {
  type        = string
  description = "Name of the existing product-data bucket with uniform bucket-level access."
}
