// The playtest's Railway services as code (AD-14, Story 1.9): Railway's TypeScript
// Infrastructure as Code. `railway config plan` previews and `railway config apply` applies,
// from a checkout linked to the playtest project (docs/playtest/runbook.md).
//
// This is a single-file project: Railway deletes any service or variable this file leaves
// out, so every variable a service reads is listed. Secrets and deploy-specific values are
// preserve(): Railway keeps the value set in the dashboard, and none is in the repo.
// Not here: Serverless (a dashboard toggle, off for both services), Caddy's generated
// *.up.railway.app domain (generated domains aren't part of the file), and the usage
// limits. No railway.json or railway.toml.
import { defineRailway, github, preserve, project, service } from "railway/iac";

const REPO = "IBE160-2026/G13-dahl-eggen-naess-ring";
// The playtest deploys from `playtest`, which takes merges from `main` only.
const BRANCH = "playtest";
// EU West (Amsterdam). Confirm the name with `railway config plan` before the first apply:
// the plan must not move a service out of it.
const EU_WEST = "europe-west4-drams3a";

export default defineRailway(() => {
  // FastAPI, one Uvicorn worker per instance. No public domain: only Caddy reaches it, at
  // backend.railway.internal:8000. With APP_ENV=playtest its entrypoint doesn't migrate;
  // preDeploy migrates once per deploy, before the new instance starts.
  const backend = service("backend", {
    source: github(REPO, { branch: BRANCH }),
    build: { builder: "DOCKERFILE", dockerfilePath: "backend/Dockerfile" },
    preDeploy: "python -m app.cli schema upgrade",
    healthcheck: "/api/health",
    replicas: { [EU_WEST]: 1 },
    env: {
      APP_ENV: "playtest",
      // The port Uvicorn listens on (backend/entrypoint.sh reads it) and the one Railway's
      // healthcheck calls. Caddy's BACKEND_UPSTREAM below must name the same port.
      PORT: "8000",
      // Only addresses in tester_codes can sign up (FR-50, AD-15).
      PLAYTEST_RECORDS: "true",
      // Supabase's session pooler, ?ssl=require (AD-14).
      DATABASE_URL: preserve(),
      // The Vercel domain, the only origin the browser uses (AD-12).
      PUBLIC_BASE_URL: preserve(),
      JWT_SECRET: preserve(),
      HASH_SECRET: preserve(),
      // Every other setting keeps its default in backend/app/settings.py. RESEND_API_KEY
      // stays unset, so the null sender is active and reset_by is `team` (AD-11).
    },
  });

  // The only way into the backend (AD-12). Its generated domain is the destination of the
  // /api route in frontend/vercel.json. Every path but /caddy-health needs the origin
  // secret; that one answers 200 from Caddy itself (infra/modes/playtest.caddy), so a
  // Caddy that never listens fails its deploy instead of turning green.
  const caddy = service("caddy", {
    source: github(REPO, { branch: BRANCH }),
    build: { builder: "DOCKERFILE", dockerfilePath: "infra/Dockerfile" },
    healthcheck: "/caddy-health",
    replicas: { [EU_WEST]: 1 },
    env: {
      CADDY_MODE: "playtest",
      PORT: "8080",
      BACKEND_UPSTREAM: "backend.railway.internal:8000",
      // Railway's edge is the only peer, so every peer is trusted (AD-10).
      TRUSTED_PROXIES: "0.0.0.0/0 ::/0",
      // The header that carries the visitor's address; the spike decides it (#92, AD-10)
      // and then writes it here as a literal.
      CLIENT_IP_HEADERS: preserve(),
      // At least 32 random bytes, the same value as in Vercel's Production environment.
      ORIGIN_SECRET: preserve(),
    },
  });

  return project("lifemode-playtest", { resources: [caddy, backend] });
});
