# Rotate the two OAuth application credentials

This is a manual operator procedure for an existing deployment. It is not a
rotation command or a completed rotation drill. The initial `register-auth`
command resumes bootstrap and deliberately leaves stored credentials alone.
Rerunning it, deleting its journals, or rerunning Terraform does not rotate an
existing credential safely.

Rotate one application at a time in an approved maintenance window. Keep its
old Entra credential valid until the replacement has been verified. A backend
credential change can restart active Container Apps revisions, so allow active
queries to finish before starting. The native validation client has no client
secret and needs no credential rotation.

## Identify the exact application and secret

Read the private authentication-registration and credential-deployment journals.
Cross-check their application/client IDs against the actual Entra registration
and the current service configuration. Record the old credential key ID, expiry,
vault, secret name, operator and rollback owner in a private rotation receipt.
After a rotation, that receipt supplements the historical bootstrap journal.

| Credential | Existing Entra registration | Existing vault secret | Consumer |
| --- | --- | --- | --- |
| Backend | `applications.backend` in `auth-registration.json` | Configured `obo_secret_name`, default `mcp-obo-client-secret` | The Container App's `obo-client-secret` reference |
| Claude | `applications.claude` in the same journal | `claude-oauth-client-secret` | Claude's saved custom OAuth client configuration |

Do not change the app IDs, redirects, API permissions, consent, accepted clients,
network rules or Fabric rights during credential rotation. If the journals do
not match current resources, resolve that mismatch before creating a credential.

## Create one replacement while the old key stays valid

In Microsoft Entra App registrations, open the exact application and its
**Certificates & secrets** page. Create an additional client secret with a clear
rotation description and an approved expiry, no longer than the initial
180-day lifetime. Do not delete or replace the old key yet. Record the new key
ID and exact expiry in the private receipt. Transfer the one-time secret value
directly into the operator's approved credential store; it cannot be retrieved
later from Entra. Microsoft documents the equivalent [addPassword operation](https://learn.microsoft.com/en-us/graph/api/application-addpassword).

## Stage the replacement through ARM

Use the included `infra/azure/credential-version.arm.json` template to write a
new version of the existing vault secret. It uses a `secureString` parameter,
has no secret defaults or outputs, and does not put values in Terraform. This
uses the same ARM control-plane mechanism as bootstrap. Keep the vault firewall
and perimeter unchanged; an operator data-plane denial is not a reason to open
them. See the [vault-secret resource contract](https://learn.microsoft.com/en-us/azure/templates/microsoft.keyvault/vaults/secrets).

Create a private parameter file locally. The following preparation step makes
no network requests. It reads the secret through a masked terminal prompt, not
a command-line argument or shell variable. Replace the vault/secret names and
expiry with the reviewed inventory. The expiry is Unix seconds for the exact
Entra expiration date. Keep the new key ID separately in the private receipt.

```sh
python3 -c '
import getpass, json, os, sys, warnings
from pathlib import Path
if not sys.stdin.isatty():
    raise SystemExit("Run this preparation step in an interactive terminal")
warnings.filterwarnings("error", category=getpass.GetPassWarning)
folder = Path(".local/azure/rotation")
folder.mkdir(mode=0o700, parents=True, exist_ok=True)
os.chmod(folder, 0o700)
destination = folder / "parameters.json"
vault = input("Reviewed existing vault name: ").strip()
secret = input("Reviewed existing secret name: ").strip()
expiry = int(input("New credential expiry, Unix seconds: "))
value = getpass.getpass("New Entra secret value: ")
if not vault or not secret or expiry <= 0 or not value:
    raise SystemExit("All reviewed inputs are required")
payload = {"parameters": {key: {"value": item} for key, item in {
    "vaultName": vault, "secretName": secret,
    "expirationEpoch": expiry, "secretValue": value}.items()}}
descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
with os.fdopen(descriptor, "w") as stream:
    json.dump(payload, stream)
print("Private parameter file prepared; no cloud change performed.")
'
```

Review only the nonsecret target fields through a trusted local interface.
Confirm the active Azure tenant and subscription. Then stage the exact prepared
version in the existing resource group:

```sh
az deployment group create \
  --subscription YOUR_REVIEWED_SUBSCRIPTION_ID \
  --resource-group YOUR_EXISTING_RESOURCE_GROUP \
  --name company-brain-reviewed-credential-rotation \
  --mode Incremental \
  --template-file infra/azure/credential-version.arm.json \
  --parameters @.local/azure/rotation/parameters.json \
  --query properties.provisioningState --output tsv
```

Require `Succeeded` and retain a sanitized deployment receipt. If staging fails,
keep the old Entra credential and the private replacement available for a
reviewed retry. Do not silently generate more keys. Do not print the parameter
file, enable CLI debug logging or upload that file as evidence.

## Verify the consumer before retiring the old key

For the **backend**, the deployed vault reference has no version suffix.
Microsoft documents automatic retrieval of newer versions within 30 minutes
and automatic restart of active revisions using that secret. Observe the
refresh/restart and readiness before running a fresh authenticated agent query.
A manual revision restart alone is not evidence that a new vault value was
resolved. Use current platform secret-reference diagnostics or private
credential-use evidence to establish adoption of the replacement; a successful
query while both credentials remain valid does not identify the key used.
See [Container Apps secret rotation](https://learn.microsoft.com/en-us/azure/container-apps/manage-secrets#key-vault-secret-uri-and-secret-rotation).

For **Claude**, writing the vault version does not update the saved connector.
The operator must enter the replacement in that connector's OAuth client-secret
field through a trusted interface, then complete a fresh connection/sign-in and
agent query. Preserve the same client ID and endpoint. The bootstrap
`export-claude-secret` command only moves a creation-time handoff; it does not
export the replacement from Key Vault.

Once replacement adoption and a fresh delegated query are independently
verified, remove only the recorded old key from the exact Entra application.
This is irreversible: an old secret cannot be restored after removal. Run
another fresh sign-in/query after retirement and retain the results. If
adoption cannot be established, leave the old credential intact and escalate
within the approved maintenance window; do not call rotation complete.

## Recovery and closeout

Before old-key retirement, restore the prior consumer reference/version or the
operator's approved prior credential if validation fails. Recheck service
readiness and delegated access. Do not extract old secrets from the running
container or weaken vault networking to recover them. After retirement,
recovery requires another explicitly reviewed replacement credential.

Record the new key ID, expiry, vault version metadata, consumer adoption,
validation times and old-key retirement in the private receipt. Preserve the
bootstrap journal as history. Remove temporary parameter/handoff files after
successful transfer and recovery closure. Keep no credential values in Git,
Terraform state, command arguments, logs or release assets.
