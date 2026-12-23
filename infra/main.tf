variable "subscription_id" { type = string }
variable "tenant_id" { type = string }
variable "region" { type = string }
variable "group_name" { default = "rg-waymark-study" }
variable "refresh" {
  default = "0 0 */8 * * *"
  validation {
    condition     = contains(["0 0 */8 * * *", "0 */3 * * * *"], var.refresh)
    error_message = "Choose the normal schedule or the short demonstration interval."
  }
}

resource "random_id" "tag" { byte_length = 5 }
locals {
  service = "waymark-${random_id.tag.hex}"
  storage = "waymark${random_id.tag.hex}"
  files = setunion(fileset("..", "*.py"), fileset("..", "*.sql"), fileset("..", "examples/*.txt"),
    fileset("..", "templates/*.html"), fileset("..", "static/*"),
  toset(["host.json", "requirements.txt", "stopwords.txt", "infra/release.py"]))
}
resource "azurerm_resource_group" "waymark" {
  name     = var.group_name
  location = var.region
  tags     = { workload = "directions" }
}
module "index" {
  source   = "./index"
  group    = azurerm_resource_group.waymark.name
  location = azurerm_resource_group.waymark.location
  account  = local.storage
}
resource "azurerm_service_plan" "consumption" {
  name                = local.service
  resource_group_name = azurerm_resource_group.waymark.name
  location            = azurerm_resource_group.waymark.location
  os_type             = "Linux"
  sku_name            = "FC1"
}

resource "azurerm_function_app_flex_consumption" "web" {
  name                                           = local.service
  resource_group_name                            = azurerm_resource_group.waymark.name
  location                                       = azurerm_resource_group.waymark.location
  service_plan_id                                = azurerm_service_plan.consumption.id
  runtime_name                                   = "python"
  runtime_version                                = "3.12"
  instance_memory_in_mb                          = 2048
  maximum_instance_count                         = 40
  http_concurrency                               = 3
  https_only                                     = true
  webdeploy_publish_basic_authentication_enabled = false
  storage_container_type                         = "blobContainer"
  storage_container_endpoint                     = module.index.package_uri
  storage_authentication_type                    = "UserAssignedIdentity"
  storage_user_assigned_identity_id              = module.index.worker
  identity {
    type         = "SystemAssigned, UserAssigned"
    identity_ids = [module.index.worker]
  }
  app_settings = {
    AzureWebJobsStorage__accountName = local.storage
    WAY_ACCOUNT                      = local.storage
    WAY_CLIENT                       = module.index.client
    WAY_CRON                         = var.refresh
  }
  site_config {
    minimum_tls_version = "1.2"
  }
  depends_on = [module.index]
}
resource "azurerm_role_assignment" "host" {
  role_definition_name             = "Storage Blob Data Owner"
  scope                            = module.index.storage_id
  principal_id                     = azurerm_function_app_flex_consumption.web.identity[0].principal_id
  skip_service_principal_aad_check = true
}

resource "terraform_data" "publish" {
  triggers_replace = [
    azurerm_function_app_flex_consumption.web.id,
    sha256(join("", [for path in sort(tolist(local.files)) : filesha256("../${path}")]))
  ]
  depends_on = [azurerm_role_assignment.host]
  lifecycle {
    replace_triggered_by = [azurerm_function_app_flex_consumption.web]
  }
  provisioner "local-exec" {
    command = "python release.py"
    environment = {
      WAY_SUB     = var.subscription_id
      WAY_GROUP   = azurerm_resource_group.waymark.name
      WAY_SITE    = local.service
      WAY_ACCOUNT = local.storage
      WAY_HOST    = azurerm_function_app_flex_consumption.web.default_hostname
    }
  }
}
output "portal" {
  value = "https://${azurerm_function_app_flex_consumption.web.default_hostname}"
}
