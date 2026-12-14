terraform {
  required_version = ">= 1.6.0"

  required_providers {
    render = {
      source  = "render-oss/render"
      version = "~> 1.9"
    }
  }

  # Remote state is strongly recommended for teams. Uncomment and configure a
  # backend before running Terraform in CI. Local state is used by default so
  # `terraform init` works out of the box for a single operator.
  #
  # backend "s3" {
  #   bucket = "your-terraform-state-bucket"
  #   key    = "spendwise/render.tfstate"
  #   region = "ap-south-1"
  # }
}

provider "render" {
  # Credentials are read from the environment:
  #   RENDER_API_KEY   - Render dashboard > Account Settings > API Keys
  #   RENDER_OWNER_ID  - starts with usr- (personal) or tea- (team)
  #
  # Waiting for the first deploy is optional. Keeping it false makes
  # `terraform apply` finish promptly; GitHub Actions triggers deploys after CI.
  wait_for_deploy_completion = false
}

resource "render_postgres" "db" {
  name          = "${var.service_name}-db"
  plan          = var.database_plan
  region        = var.region
  version       = var.postgres_version
  database_name = var.database_name
  database_user = var.database_user

  # Free Render Postgres allows only one instance per workspace, has a 1 GB
  # limit, and expires 30 days after creation. Use a paid plan for anything
  # beyond a demo.
}

resource "render_web_service" "app" {
  name              = var.service_name
  plan              = var.plan
  region            = var.region
  health_check_path = var.health_check_path

  runtime_source = {
    docker = {
      repo_url        = var.repo_url
      branch          = var.branch
      dockerfile_path = var.dockerfile_path
      context         = var.docker_context
      # Deploys are triggered by GitHub Actions (deploy hook) only after tests
      # and the container smoke test pass.
      auto_deploy_trigger = var.enable_auto_deploy ? "commit" : "off"
    }
  }

  env_vars = {
    PORT = {
      value = "10000"
    }
    DATABASE_URL = {
      value = render_postgres.db.connection_info.internal_connection_string
    }
  }

  # The Render provider can report harmless drift on free services (for example
  # maintenance_mode). These fields are managed by Render, not by this config.
  lifecycle {
    ignore_changes = [
      maintenance_mode,
      max_shutdown_delay_seconds,
      notification_override,
      log_stream_override,
      num_instances,
      previews,
    ]
  }

  depends_on = [render_postgres.db]
}
