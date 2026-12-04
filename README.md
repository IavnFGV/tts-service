# Internal TTS Service

Standalone internal TTS microservice for local speech synthesis.

## What it does
- Exposes internal HTTP endpoints: `/healthz`, `/voices`, `/v1/synthesize`
- Accepts text and a configured voice id
- Optionally accepts a playback speed coefficient from `0.1` to `5.0`
- Synthesizes speech locally with Kokoro v1.0 (fp16 ONNX build, `kokoro-onnx`)
- Returns final audio as `audio/ogg` (Opus)

## Start locally
1. Install dependencies:
   ```bash
   python -m pip install -r requirements.txt
   ```
2. Run service:
   ```bash
   python -m tts_service
   ```

## Start with Docker Compose
1. Build and start the service:
   ```bash
   docker compose up --build
   ```
2. The service will be available on `http://0.0.0.0:8000`.

## Deployment
This repository includes a GitHub Actions deployment workflow at `.github/workflows/deploy.yml`.
It runs tests and a Python dependency audit, then deploys only `main` over SSH.
Deployments are serialized, verify the SSH host fingerprint, and fast-forward to
the exact tested commit without discarding server-local changes. Builds use
`docker compose build --pull`, followed by `docker compose up -d --no-build --wait
--wait-timeout 120`; the container must pass its internal `/healthz` check.
An existing non-empty directory without a Git clone is never deleted automatically.

On the target host, the workflow expects:
- a `.env` file present in the checked-out service directory
- Docker and Docker Compose installed
- a writable host directory for persisted voices at `/srv/services/tts/voices`

Secrets required by the workflow:
- `VPS_HOST`
- `VPS_USER`
- `VPS_PORT`
- `VPS_SSH_KEY`
- `VPS_HOST_FINGERPRINT`: the negotiated SSH host key's SHA256 fingerprint,
  verified through an existing trusted connection (ECDSA on the current VPS)

Set the GitHub default branch to `main`, matching the deployed branch. The
Dependabot configuration schedules weekly pip and Actions update PRs for `main`;
enable Dependabot alerts separately in repository settings. `.dockerignore`
excludes runtime secrets, Git metadata, caches, and voice data from build contexts.
PyNaCl is pinned to the patched 1.6.2 release and builds refresh pip to 26.3 or newer.

## CPU-only operation
This service is configured to run on CPU only and does not require a GPU device.

For a low-resource VPS like `2 vCPU / 4 GB RAM`, keep `TTS_MAX_CONCURRENT_SYNTHESIS=1` and use short text inputs. That is the safest configuration for reliable operation.

## Configuration
Use `.env` or environment variables. See `.env.example`.

## Architecture decisions
- FastAPI for a small internal HTTP API
- Kokoro (82M, fp16 ONNX, ~350 MB RAM) for local synthesis; no system espeak-ng needed
- `ffmpeg` for WAV-to-OGG/Opus conversion
- voice catalog is fixed and validated; unknown voice ids fail closed
- concurrency limited by `TTS_MAX_CONCURRENT_SYNTHESIS`
- Kokoro model files are downloaded once into `TTS_VOICE_DIR`, verified by SHA-256, and loaded in the background on startup (`TTS_PREFETCH_VOICES_ON_START`)
- `speed` is accepted in `0.1`-`5.0` but clamped to Kokoro's `0.5`-`2.0`

## Available voices
Every Kokoro v1.0 English voice can be enabled through `TTS_ENABLED_VOICE_IDS`.
Ids: `af_*` / `am_*` = American female / male, `bf_*` / `bm_*` = British female / male.

- American female: `af_heart` (default), `af_bella`, `af_nicole`, `af_sarah`, `af_alloy`, `af_aoede`, `af_jessica`, `af_kore`, `af_nova`, `af_river`, `af_sky`
- American male: `am_michael`, `am_fenrir`, `am_puck`, `am_adam`, `am_echo`, `am_eric`, `am_liam`, `am_onyx`, `am_santa`
- British female: `bf_emma`, `bf_isabella`, `bf_alice`, `bf_lily`
- British male: `bm_george`, `bm_fable`, `bm_lewis`, `bm_daniel`

Enabled by default: `af_heart, af_bella, af_nicole, am_michael, am_fenrir, am_puck, bf_emma, bm_george`.
Old Piper ids (`en_US_ryan` etc.) are rejected as unknown voices.

Use `/voices` to discover them at runtime and pass `voice_id` to `/v1/synthesize`.

## Synthesis request
`POST /v1/synthesize` accepts JSON with:
- `text` — required, normalized and length-limited text input
- `voice_id` — required, must match one of the configured voices
- `speed` — optional playback speed coefficient from `0.1` to `5.0`; defaults to `1.0`

Example request:

```json
{
  "text": "Hello world",
  "voice_id": "af_heart",
  "speed": 1.25
}
```

When `speed` is omitted, the service uses `1.0`.
Values above `1.0` speak faster and values below `1.0` speak slower; Kokoro supports `0.5`-`2.0`, so values outside that range are clamped.

## GitHub secrets helper
If you want to load multiple GitHub Actions secrets into a repository from one file, use:

```bash
python scripts/gh_set_repo_secrets.py owner/repo scripts/github-secrets.example --dry-run
export GITHUB_TOKEN=github_pat_or_fine_grained_token
python scripts/gh_set_repo_secrets.py owner/repo path/to/secrets.txt
```

File format:

```text
VPS_HOST=203.0.113.10
VPS_USER=deploy
VPS_PORT=22
VPS_SSH_KEY<<EOF
-----BEGIN OPENSSH PRIVATE KEY-----
...
-----END OPENSSH PRIVATE KEY-----
EOF
```

The script uses the GitHub REST API directly. Set `GITHUB_TOKEN` or `GH_TOKEN` before running it.
