terraform {
  required_version = ">= 1.6.0"
  required_providers {
    hcloud = {
      source  = "hetznercloud/hcloud"
      version = "= 1.70.2"
    }
  }
}
provider "hcloud" {}

resource "hcloud_ssh_key" "lab" {
  name       = "telemetry-lab"
  public_key = trimspace(file(pathexpand(var.ssh_public_key_path)))
}
resource "hcloud_firewall" "lab" {
  name = "telemetry-lab"
  rule {
    direction  = "in"
    protocol   = "tcp"
    port       = "22"
    source_ips = [var.admin_cidr]
  }
}
resource "hcloud_server" "lab" {
  name         = "telemetry-lab"
  image        = "ubuntu-24.04"
  server_type  = var.server_type
  location     = var.location
  ssh_keys     = [hcloud_ssh_key.lab.id]
  firewall_ids = [hcloud_firewall.lab.id]
  user_data    = templatefile("${path.module}/cloud-init.yaml", { k3s_version = var.k3s_version })
}
resource "hcloud_volume" "ceph" {
  count     = var.enable_ceph_volume ? 1 : 0
  name      = "telemetry-ceph"
  size      = var.ceph_disk_gb
  server_id = hcloud_server.lab.id
  automount = false
}
output "server_ip" {
  value = hcloud_server.lab.ipv4_address
}
output "ceph_device" {
  value = try(hcloud_volume.ceph[0].linux_device, null)
}
