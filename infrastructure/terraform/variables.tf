variable "ssh_public_key_path" {
  type    = string
  default = "~/.ssh/id_ed25519.pub"
}
variable "admin_cidr" {
  type = string
  validation {
    condition     = can(cidrhost(var.admin_cidr, 0)) && !contains(["0.0.0.0/0", "::/0"], var.admin_cidr)
    error_message = "Set a specific trusted admin CIDR."
  }
}
variable "server_type" {
  type    = string
  default = "cx43"
}
variable "location" {
  type = string
}
variable "ceph_disk_gb" {
  type    = number
  default = 50
  validation {
    condition     = var.ceph_disk_gb >= 20
    error_message = "Allocate at least 20 GB."
  }
}

variable "enable_ceph_volume" {
  type    = bool
  default = false
}

variable "k3s_version" {
  type    = string
  default = "v1.32.5+k3s1"
  validation {
    condition     = can(regex("^v[0-9]+\\.[0-9]+\\.[0-9]+\\+k3s[0-9]+$", var.k3s_version))
    error_message = "Set an explicit K3s version."
  }
}
