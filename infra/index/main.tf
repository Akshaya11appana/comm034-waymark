variable "location" { type = string }
variable "group" { type = string }
variable "account" { type = string }

resource "azurerm_storage_account" "files" {
  name                            = var.account
  resource_group_name             = var.group
  location                        = var.location
  account_tier                    = "Standard"
  account_replication_type        = "LRS"
  allow_nested_items_to_be_public = false
  min_tls_version                 = "TLS1_2"
}
resource "azurerm_storage_table" "cache" {
  name                 = "RouteIndex"
  storage_account_name = azurerm_storage_account.files.name
}
resource "azurerm_storage_container" "buckets" {
  for_each              = toset(["ledger", "artifacts"])
  name                  = each.key
  storage_account_id    = azurerm_storage_account.files.id
  container_access_type = "private"
}
resource "azurerm_user_assigned_identity" "worker" {
  name                = "editor-${var.account}"
  resource_group_name = var.group
  location            = var.location
}
resource "azurerm_role_assignment" "access" {
  for_each                         = toset(["Storage Blob Data Contributor", "Storage Table Data Contributor"])
  role_definition_name             = each.key
  principal_id                     = azurerm_user_assigned_identity.worker.principal_id
  scope                            = azurerm_storage_account.files.id
  skip_service_principal_aad_check = true
}
output "storage_id" { value = azurerm_storage_account.files.id }
output "client" { value = azurerm_user_assigned_identity.worker.client_id }
output "worker" { value = azurerm_user_assigned_identity.worker.id }
output "package_uri" {
  value = "${azurerm_storage_account.files.primary_blob_endpoint}artifacts"
}
