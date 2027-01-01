# ?entity-Azure?canonical_name=Azure? infrastructure (?entity-Bicep?canonical_name=Bicep?)

Design pattern only, not deployed. Template compiles with ?entity-Bicep?canonical_name=Bicep? 0.50.24:
az ?entity-bicep?canonical_name=Bicep? build --file infra/main.?entity-bicep?canonical_name=Bicep?

Resources: ADLS Gen2 storage with landing/curated containers, Key Vault
(RBAC, soft delete), PostgreSQL 15 Flexible Server Burstable B1ms with
riskdatahub database, Log Analytics, Container Apps environment.

Validate without deploying (requires ?entity-Azure?canonical_name=Azure? login and resource group):
az deployment group what-if --resource-group rg-riskdatahub-dev --template-file infra/main.?entity-bicep?canonical_name=Bicep? --parameters pgAdminPassword=<from Key Vault or pipeline secret>

Deploy only after what-if review and budget alert. Password is a secure
parameter, never commit it. Delete dev resource group after demo to stop cost.
