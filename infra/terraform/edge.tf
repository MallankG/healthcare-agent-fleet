# Optional edge: a global HTTPS load balancer with a Cloud Armor rate limit in
# front of both services. OFF by default because it is not free: a forwarding
# rule is billed by the hour (roughly $18 a month) and Cloud Armor adds a
# per-policy and per-rule charge. See docs/COSTS.md.
#
# UNVERIFIED: never applied. In particular, confirm that Pub/Sub push and Cloud
# Scheduler still reach the backend once its ingress is restricted to the load
# balancer (Cloud Run documents them as allowed "internal" sources).
#
# Without it, Cloud Run still balances load across instances on its own and the
# application enforces its own rate limits (backend/app/ratelimit.py). What
# this adds: one domain for portal and API, a limit that holds across all
# instances, and abusive clients stopped before they reach (and bill) Cloud Run.

variable "enable_load_balancer" {
  type    = bool
  default = false
}
variable "domain" {
  type        = string
  default     = ""
  description = "Public hostname served by the load balancer, e.g. portal.example.org. Its DNS A record must point at the load balancer address."
}
variable "edge_requests_per_minute" {
  type        = number
  default     = 300
  description = "Requests per client address per minute before the edge starts refusing."
}

locals {
  lb = var.enable_load_balancer ? 1 : 0
}

resource "google_project_service" "compute" {
  count              = local.lb
  service            = "compute.googleapis.com"
  disable_on_destroy = false
}

resource "google_compute_security_policy" "edge" {
  count = local.lb
  name  = "hygieia-edge"

  rule {
    description = "Per-address rate limit; repeat offenders are banned for five minutes"
    priority    = 1000
    action      = "rate_based_ban"
    match {
      versioned_expr = "SRC_IPS_V1"
      config {
        src_ip_ranges = ["*"]
      }
    }
    rate_limit_options {
      enforce_on_key = "IP"
      conform_action = "allow"
      exceed_action  = "deny(429)"
      rate_limit_threshold {
        count        = var.edge_requests_per_minute
        interval_sec = 60
      }
      ban_duration_sec = 300
      ban_threshold {
        count        = var.edge_requests_per_minute * 3
        interval_sec = 60
      }
    }
  }
  rule {
    description = "Default: allow"
    priority    = 2147483647
    action      = "allow"
    match {
      versioned_expr = "SRC_IPS_V1"
      config {
        src_ip_ranges = ["*"]
      }
    }
  }
  depends_on = [google_project_service.compute]
}

resource "google_compute_region_network_endpoint_group" "service" {
  for_each = var.enable_load_balancer ? {
    backend  = google_cloud_run_v2_service.backend.name
    frontend = google_cloud_run_v2_service.frontend.name
  } : {}
  name                  = "hygieia-${each.key}"
  region                = var.region
  network_endpoint_type = "SERVERLESS"
  cloud_run {
    service = each.value
  }
  depends_on = [google_project_service.compute]
}

resource "google_compute_backend_service" "service" {
  for_each              = google_compute_region_network_endpoint_group.service
  name                  = "hygieia-${each.key}"
  load_balancing_scheme = "EXTERNAL_MANAGED"
  protocol              = "HTTPS"
  security_policy       = google_compute_security_policy.edge[0].id
  backend {
    group = each.value.id
  }
  log_config {
    enable      = true
    sample_rate = 0.1
  }
}

# /api/* goes to the backend with the prefix removed; everything else to the portal.
resource "google_compute_url_map" "edge" {
  count           = local.lb
  name            = "hygieia"
  default_service = google_compute_backend_service.service["frontend"].id

  host_rule {
    hosts        = [var.domain]
    path_matcher = "main"
  }
  path_matcher {
    name            = "main"
    default_service = google_compute_backend_service.service["frontend"].id
    route_rules {
      priority = 1
      match_rules {
        prefix_match = "/api/"
      }
      route_action {
        url_rewrite {
          path_prefix_rewrite = "/"
        }
      }
      service = google_compute_backend_service.service["backend"].id
    }
  }
}

resource "google_compute_managed_ssl_certificate" "edge" {
  count = local.lb
  name  = "hygieia"
  managed {
    domains = [var.domain]
  }
  depends_on = [google_project_service.compute]
}

resource "google_compute_global_address" "edge" {
  count      = local.lb
  name       = "hygieia"
  depends_on = [google_project_service.compute]
}

resource "google_compute_target_https_proxy" "edge" {
  count            = local.lb
  name             = "hygieia"
  url_map          = google_compute_url_map.edge[0].id
  ssl_certificates = [google_compute_managed_ssl_certificate.edge[0].id]
}

resource "google_compute_global_forwarding_rule" "https" {
  count                 = local.lb
  name                  = "hygieia-https"
  load_balancing_scheme = "EXTERNAL_MANAGED"
  ip_address            = google_compute_global_address.edge[0].id
  port_range            = "443"
  target                = google_compute_target_https_proxy.edge[0].id
}

# Plain HTTP only redirects to HTTPS.
resource "google_compute_url_map" "redirect" {
  count = local.lb
  name  = "hygieia-http-redirect"
  default_url_redirect {
    https_redirect = true
    strip_query    = false
  }
  depends_on = [google_project_service.compute]
}

resource "google_compute_target_http_proxy" "redirect" {
  count   = local.lb
  name    = "hygieia-http-redirect"
  url_map = google_compute_url_map.redirect[0].id
}

resource "google_compute_global_forwarding_rule" "http" {
  count                 = local.lb
  name                  = "hygieia-http"
  load_balancing_scheme = "EXTERNAL_MANAGED"
  ip_address            = google_compute_global_address.edge[0].id
  port_range            = "80"
  target                = google_compute_target_http_proxy.redirect[0].id
}

output "load_balancer_address" {
  value = var.enable_load_balancer ? google_compute_global_address.edge[0].address : null
}
