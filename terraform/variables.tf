variable "repo_url" {
  description = "Public GitHub repository URL that Render builds (for example https://github.com/you/spendwise)."
  type        = string

  validation {
    condition     = can(regex("^https://github\\.com/.+/.+", var.repo_url))
    error_message = "repo_url must be an https://github.com/<owner>/<repo> URL."
  }
}

variable "branch" {
  description = "Git branch Render deploys."
  type        = string
  default     = "main"
}

variable "service_name" {
  description = "Render web service name. The database is named <service_name>-db."
  type        = string
  default     = "spendwise"
}

variable "region" {
  description = "Render region. Use the same region for the web service and database."
  type        = string
  default     = "singapore"

  validation {
    condition     = contains(["frankfurt", "ohio", "oregon", "singapore", "virginia"], var.region)
    error_message = "region must be one of: frankfurt, ohio, oregon, singapore, virginia."
  }
}

variable "plan" {
  description = "Render web service compute plan. 'free' is supported by the API for demos."
  type        = string
  default     = "free"
}

variable "database_plan" {
  description = "Render Postgres compute plan. Free databases expire after 30 days."
  type        = string
  default     = "free"
}

variable "postgres_version" {
  description = "Render Postgres major version."
  type        = string
  default     = "17"

  validation {
    condition     = contains(["13", "14", "15", "16", "17", "18"], var.postgres_version)
    error_message = "postgres_version must be a supported major version (13-18)."
  }
}

variable "database_name" {
  description = "Logical database name created inside the Render Postgres instance."
  type        = string
  default     = "spendwise"
}

variable "database_user" {
  description = "Database user created inside the Render Postgres instance."
  type        = string
  default     = "spendwise"
}

variable "dockerfile_path" {
  description = "Path to the Dockerfile, relative to the repository root."
  type        = string
  default     = "./Dockerfile"
}

variable "docker_context" {
  description = "Docker build context, relative to the repository root."
  type        = string
  default     = "."
}

variable "health_check_path" {
  description = "Path Render uses for zero-downtime health checks."
  type        = string
  default     = "/health"
}

variable "enable_auto_deploy" {
  description = "Deploy on every push instead of only through the CI deploy hook."
  type        = bool
  default     = false
}
