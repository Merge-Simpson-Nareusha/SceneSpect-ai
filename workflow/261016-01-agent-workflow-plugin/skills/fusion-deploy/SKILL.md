---
name: fusion-deploy
description: Use when the user asks to deploy or redeploy Fusion API, worker, ngrok, or Swagger from this repository to the local CPU environment.
---

# Fusion local CPU deployment

For Fusion deployment requests in this repository, deploy the current checkout to the local CPU Compose stack. GPU server diagnostics are separate follow-up work; do not block this local path on SSH or GPU availability.

Run:

```bash
bash deploy/fusion-deploy.sh
```

The script validates the local `.env`, forces `FUSION_REQUIRE_CUDA=0`, builds and starts the `merge-simpson` Compose project, and checks `/ready`, worker health, `CUDA=False`, and `/docs`. It replaces only ngrok tunnels that point to the configured Fusion port, leaves other tunnel upstreams alone, and prints the public Swagger URL after checking it.

If Docker Desktop is unavailable or the local API key is missing, report the exact setup issue. Never silently switch to a GPU server or copy local secrets elsewhere.
