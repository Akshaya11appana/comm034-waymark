# Waymark

**What got lost in the edit?** Compare alternative versions of a fictional riverside walk. A 49-word draft becomes 17 words but loses the orchard, mill and river. A 24-word edit keeps all five landmarks. Open **Try three examples**, choose at least one check and select **Compare drafts**. Switch the baseline to ask the reverse question.

![Fictional route](static/bend.svg)

Use public, synthetic texts only. The field record is shared and words may appear in public rankings. The service stores a cleaned filename, time, byte count, digest, vocabulary and sentence counts. It discards the original sequence after processing. Counts can reveal content. A landmark match does not verify a real route.

## Local run

From this folder use Python 3.12 or 3.13 with an isolated environment.

~~~sh
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
# For macOS or Linux use source .venv/bin/activate instead
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m tools.rehearsal --seconds 20
~~~

Open http://127.0.0.1:5067 in a browser. The optional interval above makes a short exercise possible. Omitting the flag gives eight hours. Data stays in this process and vanishes on exit. Manual publication is available with a fresh comparison until a refresh includes that draft. The local timer uses a separate thread, while Azure uses its timer binding.

1. Try the examples and update the record manually. Each new content hash contributes once.
2. Upload a renamed copy of a sample, a new text and an identical copy of that new text together. Check for **Cached**, **Analysed**, **Shared**.
3. Leave the server running. Reload the field record after the interval. Verify that exactly one text was added. On a repeat with no inserts the addition is zero.
4. To measure the service in a second terminal with the same environment, run `python tools/measure.py http://127.0.0.1:5067 .rehearsal R1`. Use a new label each time. Measurements add test records.

## Request contract

Send 1–10 multipart files under `drafts` to `POST /compare`. Each must be plain UTF-8 .txt up to 1 MiB. Repeat the `metric` field with any combination of `words`, `starts`, `lengths`. The JSON payload preserves input order. The scanner always computes one reusable profile. Selection governs the projections returned. New content returns a temporary publication capability. Keep that value out of logs and send it only as the form field `ticket` to `POST /publish`. The report routes are `GET /record` and `GET /report.json`. `GET /health` reports the build and adapter.

## Deployment

Use an authorised, empty resource group name and a permitted Flex Consumption region. Requirements include the Azure CLI, Terraform 1.9 or newer below 2.0, Python on PATH, and a subscription with Microsoft.Web, Microsoft.Storage and Microsoft.ManagedIdentity registered. The deploying identity must be able to create resources and role assignments. Verify the selected account before planning. Run from a local, private directory outside cloud sync. Keep state, logs and plans private. These can contain sensitive provider data.

~~~sh
cd infra
terraform init
terraform fmt -check -recursive
terraform validate
terraform plan -var="region=YOUR_REGION" -var="tenant_id=YOUR_TENANT" -var="subscription_id=YOUR_SUBSCRIPTION" -out=waymark.tfplan
terraform apply waymark.tfplan
terraform output -raw portal
~~~

For regular runs set TF_VAR_region, TF_VAR_tenant_id and TF_VAR_subscription_id in your terminal instead. Use the same state and settings each time. The default group is rg-waymark-study. A three-minute timer can be selected temporarily using TF_VAR_refresh set to `0 */3 * * * *`. Remove the override and apply a fresh reviewed plan to restore the eight-hour UTC schedule. Verify the Azure timer configuration and run history. Use `terraform plan -destroy` to inspect teardown. Executing a destroy removes the saved records and stops service.

The index module owns private containers, Azure Table Storage and the worker identity. The root binds the Linux Flex app to managed identities. The release step packages only application files, applies the identity settings and checks the live fingerprint. Report tables initialise on the first transfer. Storage permissions may take time to propagate.

## Scope

A process shares four workers across requests. The first cloud miss acquires a finite blob lease and reads again. Immutable inserts and conditional snapshot writes protect committed records. A long pause beyond the lease could duplicate computation. Whole-file publication and full scans are appropriate for a small trial only. Limit access and retention, isolate tenants, add abuse controls and replace the full scan before accepting sensitive or high-volume data.

The project targets Azure. No Google Cloud deployment, BigQuery job or Google billing evidence is included. AI assistance contributed to development, tests, documentation and demonstration production. The supplied stop list follows the coursework handout.
