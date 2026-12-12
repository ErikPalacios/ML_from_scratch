---
name: project-taller-ai
description: "\"Taller de AI Engineer\" (apps/taller-ai): practice app with one build/break mini-project per C01 station; stations 1, 2 and 7 live plus the local progress board /tablero/ (phase 4, 2026-11-15) and branch support with IA Privada declared (2026-11-16); live since 2026-11-03 at taller-ai-engineer.vercel.app, linked from the portada; plan in docs/plan-taller-ai.md"
metadata:
  node_type: memory
  type: project
  originSessionId: 449c4212-4281-4327-9011-ef392db65fb8
  modified: 2026-11-18T21:43:51.651Z
---

Planned and started 2026-11-03 on branch claude/ai-engineer-learning-app-c9e379. The plan is in `docs/plan-taller-ai.md`; its section 12 holds the status.

**Goal:** training as an AI Engineer, not just interview prep. It generalizes how the user learned Docker with the Iris lab:
- Claude builds with them.
- They redo it alone.
- It gets broken and they fix it together.
- It gets broken again and they fix it alone.

They review the step-by-step on their phone in spare moments.

**Decisions the user made:**
- The app lives in this repo; the mini-projects live outside it.
- The app is information plus prompts and runs nothing.
- One mini-project per pattern: C01 is the trunk, and each other pattern is a branch covering only its distinctive 4–6 stations.
- Progress goes into **each user's own board once they register**, i.e. launch-plan Phase 5 accounts and sync. It is NOT the personal tablero-ml; I confused the two once. Until then the board is local, like tablero-demo.

**Station 1 (C01 · Datos y etiquetas) is done.** It covers phases 1–3: content, kit and app.

**Deployed 2026-11-03** to https://taller-ai-engineer.vercel.app.
- Vercel project `taller-ai-engineer`, no Git connected.
- Deploy with `vercel deploy --prod` from `apps/taller-ai`.
- Verify by matching the BUILD in prod `/sw.js` against local `dist/sw.js`, and also the kit zips' sha (`/kits/*.zip`). Vercel builds remotely and its fixed ignore list drops `.dockerignore`/`.gitignore`; `apps/taller-ai/.vercelignore` re-includes them (`!.dockerignore`, `!.gitignore`). Found 2026-11-04: the live kits had been missing them.
- The OG image comes from `apps/portada/tools/og.mjs taller-ai`.

**The portada (ml-desde-cero) now has a Taller card**, deployed from this branch.
- Layout:
  - `content/estaciones/c01-datos.json`, validated by `tools/schema.mjs`.
  - `kits/c01-datos/`: the downloadable kit.
  - `kits/c01-datos-solucion/`: the reference pipeline, not shipped.
  - `tools/build.mjs`: builds `dist/`, including the kit zip with a home-made zip writer.
  - `tools/check.mjs`: browser checks.
- The kit:
  - Fashion-MNIST marketplace simulator with a built-in feedback loop and the new class «bolsas».
  - RustFS 1.0.4 as local S3. MinIO is no longer usable: repo archived in 2026, no public image.
  - Label Studio 1.23.2.
  - A simulated labeling vendor whose errors depend on the guide.
  - `verificar.py` with 12 checks.
  - `romper.py` with 10 faults injected into world/config/infra, never into user code; the fault is hidden by a hash.
- Ports are 9100/9101/8090: 9000 and 8080 are taken by the user's own Python processes.
- Every guided command was run in a clean folder, and the `salida` fields are real.
- Every fault's documented fix was verified.
- Fact-check: 12 fixes applied.

**Every station has a «Precálculos» section** (the user asked for it, 2026-11-03).
- It holds back-of-envelope sums at both scales, C01 and the taller, plus what each one decides.
- Each sum carries either a real-output check command or a pointer to the Guiado step that confirms it.
- Schema key: `precalculos`. It also appears in GUION.md between step 0 and step 1.

**Station 1 has two «desde cero» practices** (user asked 2026-11-03: practice the whole labeling/versioning process from scratch, tiny dataset). No kit; each has its own page under the station URL.
- «Antes de producción» (10 Fashion-MNIST photos, playera/tenis, 3/1/1 per class → DVC on local RustFS, contract, data card, model with lineage).
- «En producción» (same folder; 11 arrivals incl. new class bolsa, a re-uploaded test photo, a seller error; budget 8 → dataset-v2 with frozen test → modelo-v2 vs v1 on same test → reproduce v1 by tag).
- Since 2026-11-04 (user asked, for clarity) the kit project also has its own page, `/c01/datos/proyecto-con-kit/` (`cuerpoProyecto` in dojo.mjs, `e.kitUrl`). The station page keeps only the map, «Por dónde ir», concepts and review. Stations without practices (7) keep everything on one page.
- Content: `content/estaciones/c01-datos/practicas/*.json` (schema `practica`; step code comes from `desde` paths). Tested scripts and `probar.sh` (end-to-end in a clean folder, labels via API) live in `kits/c01-desde-cero-solucion/`. Ports 9200/9201/8091.
**Dojo design (TrueML brand) applied to station pages** (2026-11-03): Claude Design project 2f7fa933-658b-42d2-bcc8-e9e33084143f («Dojo Estacion 01.dc.html»). In that project «Dojo» is the Taller's new name, under the brand TrueML; there is also a «Dojo TrueML.dc.html» home and a «Portada TrueML.dc.html» for the portada (not applied yet).
- `tools/dojo.mjs` renders station and practice pages; `site/dojo.css` holds the --tm-* tokens; `tools/trueml-mark.js` is a byte-exact copy of the design's T generator, run at build time.
- How the files were read: DesignSync needs /design-login, which isn't available in this app. With claude.ai signed in in the browser pane, a same-origin fetch to `/design/anthropic.omelette.api.v1alpha.OmeletteService/GetFile` (Connect JSON `{projectId, path}` → base64 `content`) works.

**Station 7, Empaquetado (Docker), is live** (2026-11-04).
- Built on the user's Iris lab (gateway + v2 model server, copied as-is). The learner writes deps, .dockerignore, the Dockerfiles, compose and a push to registry:2 on :5050 (port 5000 is taken by macOS AirPlay).
- 11 checks, 6 faults; tested with `kits/c01-empaquetado-solucion/probar.sh` and `probar-fallas.sh`.
- Steps 9–10 added 2026-11-04 (user asked): pull from the registry into a code-less `servidor/` stack (gateway on 8081, model server unpublished), and model weights inside vs outside the image (`Dockerfile.volumen`, `iris-volumen` on 9001, plus the «pesos» precálculo).
- **Station 7.1 (AWS: ECR + EC2) is planned, not built.** The user chose ECR + EC2 but has no AWS account yet. Real outputs need their account: they install the AWS CLI and sign in themselves. Plan in docs/plan-taller-ai.md §12.
- Docker gotcha on this Mac: use a temporary DOCKER_CONFIG whose `cli-plugins` is a directory symlink. Never `ln -sf` into it: once that overwrote ~/.docker/cli-plugins with self-links. They were fixed by relinking to /Applications/Docker.app/Contents/Resources/cli-plugins.

**The portada (ml-desde-cero) was redesigned as TrueML** («Portada TrueML» design; commit 59f1051), deployed 2026-11-04 to https://ml-desde-cero.vercel.app (files byte-identical to local dist, qa.mjs clean). The two beta-fixes texts (nine sheets incl. the recorrido; demo «en inglés») are in it.
- Data-driven from site.json and data/dojo.json.

**The home page** has three parts:
- a C01 intro;
- the C01 metro map, imported from the recorrido cheat sheet via `tools/importar-mapa.mjs` → `content/mapa-c01.json` (re-run it when the sheet changes);
- «Cómo se usa el taller».

**Gotchas:**
- On this Mac, `docker pull` hung on `docker-credential-desktop get`. Workaround: a temp `DOCKER_CONFIG` without `credsStore`, with `cli-plugins` symlinked.
- DuckDB 2.0 relations have no `fetchone()`; use `con.execute(...)`.
- `romper.py` edits `config.yaml` line by line (`editar_config`) so its comments survive.

**Phase 4, «Tu tablero», is live** (2026-11-15, commits 167eb39 + 0b50ebd on claude/taller-progress-dashboard-746ce5, not merged): `/tablero/`, local (localStorage key `dojo-tablero`), offline, no account.
- One JSON per app (`app: "dojo-tablero"`, v1), ISO UTC on every step — the user asked for this so account sync later needs no format change.
- Reuses the tablero-ml engine: `ops.mjs` takes `opts.schema`, `model.mjs` exports `checkShape`; copy in `site/tablero/motor/` via `tools/motor.mjs` (check flags drift). The Dojo has its own doc schema; v3/v4 were NOT added to the board's model.
- Kits: `taller/registro.py`; verificar.py logs runs, romper.py logs closed faults with real minutes; CLAUDE.md asks `date -Iseconds`.
- Rounds always in full: Construir con ayuda / Construir solo / Romper con ayuda / Romper solo (kit keys stay guiado/solo/romper_ayuda/romper_solo).
- `vercel link` writes `.env.local` (OIDC token) and appends to .gitignore: revert the .gitignore lines; `.vercelignore` excludes `.env*.local`.

**Station 2, Versionado y linaje, is live** (2026-11-15, commits ff20fe8 + 39afbaa on claude/dojo-estacion-2-fc51ca, branched from phase 4, not merged; BUILD 99f7c8d64f06 sha-verified).
- RustFS on 9300/9301 with buckets `fotos` + `ml-datos` (versioned); deterministic world (`mundo/crear.py`, toy 64×64 JPEGs, no downloads), parent snapshot ds-2026-08-01 pre-published.
- Learner writes 7 pipeline steps + `dvc.yaml` (DVC = DAG/cache stand-in for the orchestrator, no remote); 12 checks, 7 faults; `probar.sh` / `probar-fallas.sh`; `contenido.py` builds the station JSON from their logs (no hand-copied outputs).
- RustFS rejects `s3:if-none-match` in bucket policies (tested); conditional PUT passes over a delete marker (tested, matches AWS docs).
- sync.mjs marked station 2 ready in portada and Sensei data, but those two apps were NOT redeployed.
- Mold weaknesses noted in plan §12 for phase 5.

**Branches are supported** (2026-11-16, commits c988761 + cebab32 on claude/intelligent-tesla-434434, branched from station 2, not merged; BUILD 18e736b81c54 sha-verified, live at /#ramas).
- `content/ramas.json` declares IA Privada (absorbs LLM/RAG): 8 stations, all «próximamente», each with explicit T stage and where it runs; RAG without renting GPU = stations 1 → 5 → 6 (Mac only).
- `tools/lineas.mjs`: a station has `caso` (trunk) or `rama`; URL `/<línea>/<id>/`, slug `<línea>-<id>` (= tablero id, so old boards migrate untouched), stage from the station if given.
- Schema key `c01` renamed `ref` with an alias (stations 1, 2, 7 not rewritten; their pages and kits are byte-identical). Scale label comes from the line («En C01», «En el despacho»).
- Next branch station: kit `kits/ia-privada-<id>/`, JSON `content/estaciones/ia-privada-<id>.json` with `"rama"` and `"etapa"`; portada, tablero and sync pick it up.

**Station 3, Entrenamiento, built 2026-11-17** (branch claude/otra-sesion-4294eb from main; merged to main for deploy).
- World: real Fashion-MNIST t10k (10,000 photos, sha-checked download) as 56×56 JPEGs in RustFS 9400/9401 (buckets fotos, ml-datos, ml-ckpt); snapshots ds-2026-08-01 / ds-2026-09-01 in station-2 format (6,999 train · 1,524 val); champion trained by `mundo/equipo.py`, registered in MLflow (official image ghcr.io/mlflow/mlflow:v3.18.0 on 5400, SQLite + volume; no boto3 in that image, so artifacts on the volume) as classifier v1 @champion (81.50 %).
- Learner writes pipeline/datos.py, humo.py, entrenar.py, comparar.py and pipeline.yaml; `mundo/orquestador.py` is the Argo stand-in (`--apagon S` SIGKILLs the gpu step). CPU training is bit-exact: resume after kill gives the same weights hash (1dd4df0969d8…). 5 seeds σ = 0.62 pts.
- 12 checks, 6 faults; probar.sh ≈ 15 min, probar-fallas.sh ≈ 10 min; contenido.py builds the JSON from their logs. Epoch ≈ 6.5 s on the M4 when idle: timing-based kills must be ≈ 15 s.
- Gotchas: `git revert -q` doesn't exist (fails silently in scripts); romper respaldo must keep paths (two requirements.txt); an in-process verificar after `pip install` sees the old PIL — read importlib.metadata.version.
- Discrepancy kept on purpose: C01 warm-starts from the champion; Sensei's Alba starts from ImageNet. Step 4's «ojo» mentions both.

**Station 4, Gate de evaluación y registry, live 2026-11-17** (commit 5df05ea, pushed to main from branch claude/estacion-5-39d44d — the session started as «estación 5» by mistake; BUILD 86d009794440 and kit sha verified live).
- World: RustFS 9500/9501 + MLflow 5500; frozen `golden-v1` (1,000 photos with slices, manifest sha 0061343a…, deterministic); registry v1–v3 (@champion = v3) and two October candidates (good one + `-proveedor` with 45 % of camisas mislabeled). crear.py ≈ 4 min.
- Learner writes evaluar.py / gate.py / registrar.py; `gate.yaml` (margin 2.4 = noise of 1,000 photos), `mundo/revisiones.json` stands in for PR history, `corrida.yaml` holds versions by number. 10 checks, 6 faults.
- Check ids must be kebab-case (schema `id`); trunk stations must use the old `c01` key, not `ref` (test-tablero asserts it).
- The browser pane refused localhost in that session; headless `npm run check` covered layouts.

**Station 5, Export, engine y paridad, live 2026-11-17** (commit 5266285 on main from branch claude/estacion-5-2ccce3; BUILD 3105e4a36ead and kit sha verified live; portada «6 de 12» and Sensei e05 link it).
- TensorRT stand-in: ONNX Runtime 1.32.0 on CPU. Engine = ONNX with FP16 weights (`onnxruntime.transformers.float16`, keep_io_types) + graph saved with ORT_ENABLE_ALL (FusedConv, NCHWc; ORT itself warns it's hardware-specific). On CPU the FP16 weights fold back to FP32, so d ≈ 0.013. Build is byte-reproducible (used by the `engine-champion-cambiado` fix).
- World: RustFS 9600/9601 (ml-datos, ml-ckpt), MLflow 5600; same golden-v1 (0061343a…), cal-2026-09 for int8, v1–v4 (v3 @champion with engine, v4 @challenger engine=pendiente). crear.py ≈ 2.5 min.
- Learner writes exportar/construir/paridad/latencia/registrar. FP16 parity a1 100 %; int8 2× faster but a1 98.9 %, d 0.88 → «frena». dynamo=True gives opset 18 when 17 is asked (the train-mode trap did NOT reproduce on torch 2.15). Latency: open-loop Poisson 600/1200 req/s, 5 alternating rounds, median p99, holgura 15 % (Mac noise ≈ 8 %).
- 10 checks, 6 faults (receta-sin-revisar, pesos-cambiados, runtime-distinto, engine-champion-cambiado, firma-cambiada, mlflow-caido).
- The browser pane refused localhost again; headless `npm run check` + live page covered it.

**Station 6, Código de serving, built 2026-11-17** (branch claude/estacion-6-2bdc89 from main; merged to main for deploy).
- Triton stand-in `mundo/triton_dojo/servidor.py` (Starlette + ORT CPU): parses real config.pbtxt (own protobuf-text parser), KServe v2 HTTP + binary extension, dynamic batching, queue REJECT, instance_group KIND_CPU, warmup, Triton flags; the gateway uses the official `tritonclient[http]` 2.75.0 aio client unchanged. Folder must NOT be named `triton` (PyTorch does `import triton`; `mundo/` is on sys.path).
- Ports: RustFS 9700/9701, MLflow 5700, Triton 8700, gateway 8701; `mundo/servicios.py arrancar|parar|reiniciar|estado`.
- Learner writes servir/armar.py, config.pbtxt, gateway/app/revision.py + main.py (`crear_app(triton, reglas, modelo)`), gateway/tests (30 tests). 12 checks, 6 faults (plazos-invertidos, limites-flojos, modelo-equivocado, labels-desordenados, triton-trabado via SIGSTOP, mlflow-caido = serving stays green).
- Starlette 1.x removed `on_event` (use lifespan) and warns that TestClient wants httpx2 (filtered in pytest.ini).

**Station 8, CI/CD y registro de imágenes, live 2026-11-18** (commit db5215e on main from claude/dale-estacion-8-10a9fa; BUILD 27fe454cb45b and kit sha verified live; portada «8 de 12», Sensei e08 links it).
- Stand-ins: the forja (mundo/forja.py + acciones.py, runs the real Actions YAML: on/needs/if/outputs/permissions/environment, PR merge commit, required check, approvals without self-approval), ECR del dojo (Starlette proxy container on 5800 in front of registry:2.8.3: repos, expiring creds, roles, immutable tags), nube.py (OIDC trust policy by `sub`, lifecycle policy + preview), gitops.py (post-receive hook, admission by digest; staging 8801, prod 8802), escaner.py (Trivy flags, example advisories DOJO-…), Triton from station 6 in a container with a 364 B toy model.
- Gotchas: Docker Desktop's daemon can't reach a host process on localhost for push (proxy must be a container); `docker login` with a DOCKER_CONFIG without credsStore still uses the keychain if docker-credential-osxkeychain is on PATH (jobs use a PATH with only docker); a one-line `run:` with « #» is cut by YAML; `&` background jobs in Bash die with the call — use run_in_background; probar.sh must `compose down` the old folder before rm -rf.
- 12 checks, 6 faults (check-fantasma, confianza-abierta, tag-movible, aviso-critico, despliegue-por-tag, retencion-agresiva); merge→prod ≈ 26 s + approval; rollback ≈ 6.5 s.

**Station 9, Kubernetes, live 2026-11-18** (commit e51a82f on main from claude/dale-estacion-9-f734d4; BUILD dd2d63bed029 and kit sha verified live; portada «9 de 12»).
- Real Kubernetes: kind 0.33 + kindest/node:v1.35.5 (kind uses kubeadm v1beta3 there: kubeletExtraArgs as a map), 1 control plane + 6 workers (cpu-a/b with 4 allocatable CPU via system-reserved; t4-a1/b1/a2/b2 with nvidia.com/gpu: 1 patched into node status + taint). 4 T4 because maxSurge 1 needs a free T4 per zone. Registry 5900 (kind local-registry pattern), NodePort 30901 → localhost:8901, KUBECONFIG in .kube/config. No venv (stdlib + kubectl).
- Learner writes k8s/triton.yaml, gateway.yaml, pdb.yaml, hpa.yaml (skeleton = comments only; kustomize accepts it). 12 checks, 6 faults (memoria-corta, sin-requests, sin-endpoints via kustomization patches + git revert; zona-acordonada; registro-caido; arranque-lento 75 s engine vs 60 s startup).
- Content written by an Opus subagent via kits/c01-kubernetes-solucion/contenido.py from probar.sh (≈ 15 min) + probar-fallas.sh (≈ 30 min) logs.
- Gotchas: gateways restart if started before Triton; PDB always «configured» on apply; rollout stuck when HPA filled CPU nodes; 1,200 px photo costs ≈ 5 ms CPU, 12 MP ≈ 55 ms (HPA demo uses --12mp at 60/s → 3→6).

**Station 10, Rollout seguro, live 2026-11-18** (commits f51a31f + 5118d17 on main from claude/estacion-10-c9260f; BUILD 95efb46463d8 and kit sha 536f8e317ece verified via `vercel curl --deployment`; portada «10 de 12»).
- Real Argo Rollouts v1.10.2 (ALB traffic routing works on kind: Argo writes `alb.ingress.kubernetes.io/actions.<stable>`; the dojo «ALB» pod in `dojo-alb` applies it) + Prometheus v3.15.1 on 9910 (labels `hash` = rollouts-pod-template-hash, `modelo`). Cluster dojo-rollout, registry 5910, ALB 8910. Toy models from `kits/c01-rollout-solucion/fabricar.py` (needs a venv with onnx). Registry of models = file (`mundo/modelos.py`).
- 12 checks, 6 faults (peso-fantasma, bake-corto, alias-atrasado, par-cruzado, canary-dudoso [PSI catches it], fuga-en-el-bake [runbook]). probar.sh ≈ 50 min, probar-fallas.sh ≈ 30 min; contenido.py by an Opus subagent.
- Real findings kept in content: p99 relative rule false-alarms twice (n too small; histogram buckets <50 ms → n 500 + 50 ms floor); shadow p99 on the Mac 1.1–1.34× (dojo umbral 1.5×); rollbackWindow only fast-tracks going back to an OLDER ReplicaSet (forward again re-runs the canary); a Rollout naming a missing AnalysisTemplate is InvalidSpec; progreso.json tracked in the kit's git blocked `git revert` (kit .gitignore now ignores it and BITACORA.md — so in THIS repo they must be `git add -f`); a saturated Mac makes a good canary abort (`kubectl argo rollouts retry`).
- Vercel Security Checkpoint (403, «Código 705») kicks in after heavy curl polling of the live site: verify with `vercel ls <proj> --prod` + `vercel curl <path> --deployment <url>` instead.

**Station 11, La request en vivo, live 2026-11-19** (commit 26ad323 on main from claude/estacion-11-45b8f9; BUILD 0368ff38f67e and kit sha b353f454… verified via `vercel curl --deployment`; portada «11 de 12», Sensei e11 links it).
- No Kubernetes: the gateway "nodes" are compose containers (`nodo-a`/`nodo-b`, image dojo-c01-nodo:11, kit mounted at /kit) running `mundo/runtime.py` (CRI log writer + kubelet rotation/restart); Fluent Bit 5.1.5 per node, RustFS :9950, Prometheus v3.15.1 :9952 (file_sd over nodo/descubrimiento/pods.json with real `__meta_kubernetes_*` labels), Triton :8955, dojo ALB :8950 (JWT, target group by readiness, metrics :8957), vigía :8956, 5 req/s background traffic; yesterday's log pre-loaded in S3.
- Learner writes rastro.py, prometheus.yml, reglas.yml, fluent-bit.conf, diario/a_parquet.py. 12 checks, 6 faults; probar.sh ≈ 15 min, probar-fallas.sh ≈ 20 min; contenido.py by an Opus subagent.
- Gotchas: Docker Desktop VirtioFS doesn't deliver inotify for host-appended files and caches file size (Prometheus read a truncated yml) → logs live in container volumes, `mundo/recargar.py` waits for matching sha256, mount folders not files; Fluent Bit s3 default retry gives up after ≈ 6 tries (≈ 30 s) and quarantines silently (`no_limits` capped to 5) → `retry_limit 60`; ALB fails open when all registered targets are unhealthy (503 only with none registered); a kit `.gitignore` entry `nodo/` also hid `mundo/nodo/` → anchor with `/`; never edit a bash script while it runs.

**Station 12, Monitoreo y reentrenamiento, live 2026-11-19** (commit e600948 on main from claude/trusting-lamarr-ed0303; BUILD 22dbca16bb96 and kit sha ee371581… verified via `vercel curl --deployment`; portada «12 de 12»). Last trunk station: all 12 C01 stations have a taller.
- World: compose RustFS :9960, Prometheus v3.15.1 :9962 (self-scrape, 15 d retention), Alertmanager v0.34.2 :9963, Pushgateway v1.11.5 :9964; Mac processes: Triton :8965, 2 gateway pods :8961/:8962 (station-11 rastro solved), buscapersonas :8966 (pager/Slack/tickets/dead man's switch), 5 req/s. `mundo/historia.py`: 60 days of Parquet+events in S3 (stories: app mobile 5.2 at D-16, abrigos drift D-5, isolated PSI days, botines n<5,000) and 8 days of Prometheus metrics via `promtool tsdb create-blocks-from openmetrics`; «ayer» frozen in nodo/historia/mundo.json.
- Learner writes reglas.yml (burn rate 14.4×/6× multiwindow, low-confidence vs 7d avg, MonitoringJobStale, Watchdog), pruebas.yml (promtool test rules), alertmanager.yml (url_file, inhibition by slo), diario/monitoreo.py, disparador.py (one ticket per cause), muestras.py (Label Studio queue). 12 checks (hidden promtool tests), 6 faults; probar.sh ≈ 25 min, probar-fallas.sh ≈ 50 min; contenido.py by an Opus subagent.
- Gotchas: no 5xx → ratio is empty not 0 (`or vector(0)`); promtool test max 10,000 samples/query (7 d at 1m eval = 10,080 → use 2m); rule backfill must end before live head; DuckDB 2.0 can't register lists or after a half-read fetchone(); Prometheus sends endsAt = 4 × max(eval, 1m resend) so a broken Prometheus→AM path still delivers the Watchdog ≈ 4 min (latido lost ≈ 6.5 min); after inhibition lifts the alert waits the group's next group_interval; RGB→BGR preprocess bug is invisible without labels (PSI 0.019) → fault uses «no /255» instead; editing probar-fallas.sh while it runs broke it again → run a copy.

**RAG training · station 1, Conectores y parsing, live 2026-11-25** (commits on main up to 51db417; BUILD 9484aeae9919 and kit sha 56c71f89… verified live; first branch station with a taller, /rag/ingesta/; it is phase 13 of docs/plan-ia-privada.md §7).
- No Docker: `mundo/fuentes.py` (stdlib HTTP, port 8120) serves 4 fictional sources: wiki (pagination by «siguiente», own read restrictions that inherit, 10 req/s + 429 Retry-After), Drive (changes feed startPageToken/newStartPageToken, allowFileDiscovery, a shared drive that can be lost), Jira (JQL at minute precision in the account zone UTC−6, security levels, «reportero»), policies (git blob sha). crear.py = day 1 (101 docs), avanzar.py = day 2 (17 changes). PDFs written by mundo/pdf.py, read with pypdf 7.1.1; HTML with beautifulsoup4 4.15.0.
- Learner writes conectores/{http,wiki,drive,jira,politicas}.py, parsing.py, almacen.py (texto/<sha256 crudo>.json, catalog with ACL clauses + tombstones), ingestar.py (main given). Skeleton generated from the solution by `hacer_esqueleto.py`. 11 checks, 6 faults; probar.sh ≈ 45 s, probar-fallas.sh ≈ 2 min; contenido.py builds the JSON from their logs.
- Mold changes: build.mjs excludes fuentes/ and almacen/ from zips; test-tablero counts taller stations across all lines and requires the old `c01` key only on trunk stations. Branch stations use `ref`.
- Gotcha: Vercel's ignore step (`git diff HEAD^ HEAD -- .`) skips the build when the last pushed commit is a merge of origin/main whose first parent already has the taller-ai changes: push a commit touching apps/taller-ai after the merge (documented in the app README).
- Next RAG station: 2, Chunking con contexto (phase 14).

**Why:** the user is a production novice ([[user-profile-mle-prep]]) and learns best by building and breaking.

**How to apply:**
- Next is phase 5 (the user does the 4 rounds of station 1 and imports progreso.json); the C01 trunk is complete.
- Name the rounds in full ([[feedback-no-invented-codes]]).
- Follow [[feedback-cheat-sheet-style]].
- Each phase fits one 5-hour window ([[feedback-phase-size-usage-limit]]).
- Deploy only when asked; disconnect Git right after `vercel link` ([[project-public-launch]]).
- Related: [[project-cheat-sheets]], [[project-tablero-ml]].

**RAG station 2 «Chunking con contexto» live 2026-11-26** at dojo.trueml.app/rag/chunking/ (fase 14 of plan-ia-privada). Kit input = real station-1 output + 3 long docs; tokenizer = intfloat/multilingual-e5-small (pinned revision + sha256, downloaded by mundo/tokenizador.py) — the dojo's embedding model, station 5 should reuse it. 10 checks, 6 faults. Next: RAG station 3 (permisos). Local main checkout is dirty/behind: publish by `git push origin HEAD:main` from the worktree.

**RAG station 3 «Permisos en cada chunk» live 2026-11-26** at dojo.trueml.app/rag/permisos/ (fase 15 of plan-ia-privada). Input = real station-2 output (154 chunks/105 docs + acl_leida) + fictional directory (14 people, 13 nested groups, a cycle, an external, a new hire) + 6 permission events; mundo/avanzar.py simulates the morning 9:00–10:30 with a fake clock, runs the person's revocar.py every cada_segundos and the 10:00 reindex, and measures exposure via buscar.visibles(). Only pyyaml. 9 checks, 6 faults. build.mjs now excludes indice/ from zips. Next: RAG station 4 (golden set).

**RAG station 4 «Golden set» live 2026-11-26** at dojo.trueml.app/rag/golden/ (fase 16 of plan-ia-privada). World = real station-3 index at 10:30 (corpus-2026-11-21, 154 chunks) + re-ingests of 22 (shift, edit, delete, merge) and 23 (fault: pairwise merge), 79 expert candidates with real defects, 7 afinado examples, read-only registry (`subir()` refuses overwrite), `mundo/evaluar.py` gate preview. Learner writes JSON Schema (Draft 2020-12 if/then) + esquema/parecidas/splits/contaminacion/publicar/armar/reanclar. 11 checks, 6 faults; probar.sh ≈ 5 s, probar-fallas.sh ≈ 4 s. Candidates keep their corpus; `golden/anclas.json` translates them. build.mjs excludes golden/. Next: RAG station 5 (embeddings e índice híbrido).

**RAG station 5 «Embeddings e índice híbrido» live 2026-11-26** at dojo.trueml.app/rag/indice/ (fase 17 of plan-ia-privada; main c13e526, BUILD 185d7e392ed4, zip sha 36a4c246… verified live). World = real station-4 output (corpus-2026-11-22, 151 chunks; golden-v2 in `mundo/entrada/registro-golden/` because build.mjs drops any `golden/`), e5-small @614241f6 + MiniLM-L6 @1110a243 pinned with sha256 (`mundo/modelos.py`, 578 MB, `DOJO_MODELOS` copies), pilot index (MiniLM) behind alias c11, API `mundo/servicio.py` :8150, `noche.py`, `evaluar.py` monitor. Recall@8 test: BM25 93.2, MiniLM 85.1, e5 98.6; query with other model 21.6. numpy 2.5.5 needs Python ≥ 3.12. 11 checks, 6 faults (damaged-vigente faults fixed by `alias.py volver` + `noche.py`). config.yaml lives only in mundo/esqueleto (else duplicated in zip). Next: RAG station 6 (retrieval + reranker, RRF over `buscar.Buscador.bm25/.vectores`).

**RAG station 6 «Retrieval y reranker» live 2026-11-27** at dojo.trueml.app/rag/retrieval/ (fase 18 of plan-ia-privada). World = station-5 e5 index `c11-e5-2026-11-22` behind alias c11 (station-5 pipeline files shipped as given). Reranker `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` @1427fd65, `onnx/model_qint8_arm64.onnx` (119 MB, Apache-2.0) + sha256; models 623 MB total. RRF k=60, permissions filtered before top-k, rerank_n 20 → k 8. Recall@8 test (37 q): BM25 93.2, vectores 98.6, fusión 100, +reranker 100; recall@3 87.8 → 94.6; reranker ≈ 300 ms/20 pairs. Ceiling effect: faults that don't move recall@8 are caught by stub cases in verificar.py + recall@3/MRR/«cortos»; page teaches sample size (≈ 20 pts detectable with 37 q). 8 checks, 6 config faults. `contenido.py` builds the JSON from probar.sh logs — never edit probar.sh while it runs, run it alone (CPU contention skews latency). Next: RAG station 8 (API con citas, fase 19; RAG 7 reuses IA Privada station 1, fase 10).

**IA Privada branch · stations 1–2 live 2026-11-27** (main 6dddf0c, BUILD 9474b3dd1667, zip shas verified; fase 10 of plan-ia-privada). /ia-privada/modelo-local/ and /ia-privada/cuantizacion/. Branch mold in tools/dojo.mjs: station hero shows «Corre en: <donde>» + how it enters the sin_gpu route (`corre` arg of hero()); «Lo que viene» card shows N de M listas + route (IA Privada stays there: no `compara`). Kits use only stdlib (`python3`, no venv) + Homebrew llama.cpp 1.1.0; models cached in ~/.cache/trueml-dojo/qwen3-0.6b (TRUEML_MODELOS copies). St1: llama-server :9931, Qwen3-0.6B Q8_0 (ggml-org @afe8ad35), client pipeline/llm.py = the contract RAG station 8 reuses (RAG 7 = this station); 10 checks, 6 faults (port moved, 0.0.0.0, -np 4 splits -c, no --api-key, no --reasoning, --chat-template llama3). St2: f16 → Q8_0/Q4_K_M/Q2_K, servido() on :9932, perplexity + 12-question exam; 6 checks that read the data, not the config; 6 faults. Gotchas: llama-server warms up by itself (a «no warm-up» fault isn't real); cache_prompt defaults true and changes numerics (exam needs cache_prompt false); explicit -np turns off unified KV. test-tablero no longer assumes IA Privada has no tallers. Next IA Privada station: 3 (vLLM, GPU rentada).

**RAG station 8 «La API con citas» live 2026-11-27** at dojo.trueml.app/rag/rag-api/ (fase 19 of plan-ia-privada; main 2337a61, BUILD 2f1dfef62049, zip sha 655e17ba… verified live). Learner writes prompt.py, citas.py, guardas.py, api.py (FastAPI 0.165.0 + uvicorn 0.54.0, SSE events fuentes → token… → fin|error); given: station-6 retrieval, IA Privada 1's llm.py (+ `ventana()` from /props), sse.py, preguntar.py, mundo/servidor.py (LLM :9931) and mundo/api.py (API :9932). Corpus gains a poisoned Drive doc (drive:d40#000) that Qwen3 0.6B really obeys without the guard. «No sé» threshold −1.0 chosen with dev. TTFT p95 ≈ 0.45–0.9 s (reranker ≈ 300 ms is half; llama-server --cache-prompt makes repeated questions far faster). 11 checks, 6 faults (citas.contra k, cache key without persona, 200 ms limit, PARALELO=8, drive unreviewed, retrieval 150/150/24 → p95 3.1 s). RAG station 7 has no page: `"misma": "ia-privada/modelo-local"` in ramas.json is honoured by build.mjs, the rama row, tablero (not «próxima») and trueml sync (RAG 8/12). Models (1.4 GB) cached in ~/.cache/trueml-dojo/rag/ — `DOJO_MODELOS` now hard-links. **Mac disk is ~99 % full (filled to 935 MB free mid-run): link, never copy models.** Next: RAG station 9 (gate de evals, fase 20).

**RAG station 9 «Gate de evals» live 2026-11-27** at dojo.trueml.app/rag/gate/ (fase 20 of plan-ia-privada; main ae324fd, verified live, portada «C11 · 9 de 12»). Learner writes correr.py (HTTP to station-8 API with each persona's key + `Cache-Control: no-cache`, which api.py now honours), metricas.py (doc-level recall over the prompt context, leaks, cites to an expected source, «no sé» right/wrong, Wilson, p50/p95), juez.py (given rubric, JSON `{"error": bool}`, cache keyed by model+rubric+answer, kappa, calibrar vs 68 hand-labelled real answers in mundo/entrada/calificaciones.jsonl) and gate.py (paired non-inferiority, margin 0.10 + observed drop ≤ 0.03, rules comparable/sin_cache/juez/permisos/recall ≥ 90 %/exactitud, lists flips, promover → corridas/VIGENTE). Judge = Qwen3-4B Q4_K_M (ggml-org @2f3b082b, 2.5 GB) on a 2nd llama-server :9933 (juez.env); measured judges: 0.6B κ 0.31, 1.7B κ 0.51 (FP 11/19), 4B κ 0.75 FP 3/19 → dojo FP cap 20 % (C11 10 %), stated on the page. Proposals via mundo/propuesta.py: umbral-bajo (recall 100 % but 2 hallucinations → blocked), k-2 (3 lost/3 won, recall 89.2 → blocked). TTFT is info only: p95 swings 2.6–3.6 s between identical runs on this busy 16 GB Mac. 8 checks (`--rapido` skips the 2-min examen; romper uses it), 6 config faults (examen-con-cache, examen-con-dev, juez-es-la-api, margen-ancho, sin-parear, contra-la-ultima). Kit models ≈ 3.9 GB; dev copies hard-linked in the session scratchpad. Next RAG: optional 10–12; IA Privada fase 21 (stations 5–6) can now build on stations 8–9.

**IA Privada station 3 «Servir con vLLM bajo carga» live 2026-11-27** at dojo.trueml.app/ia-privada/vllm/ (fase 11 of plan-ia-privada). First GPU-rented station; no GPU account yet, so steps 0–5 and the 6 faults run against «el vLLM del dojo» (kits/ia-privada-vllm/mundo/vllm_dojo.py: stdlib simulator of vLLM 0.34.0's API + /metrics, L40S back-of-envelope timings in real time; mundo/servidor.py puts mundo/bin/vllm on PATH when no real vllm). Learner writes servidor.env, servir.sh (vllm serve), carga.env, pipeline/carga.py (closed 8 + open Poisson, own seed per test so prefix cache doesn't cheat), pipeline/reporte.py (nearest-rank percentile, p95 interval, goodput, 3-valued verdict), gpu.env. mundo/gpu.py: plan (time+cost), receta (RunPod form from servir.sh via a fake vllm that prints args), vigilar (Mac process terminating the pod via RunPod API v2 at the cap), estado, apagar. Schema gained `donde: "gpu"`; with salida null the page shows «Salida pendiente» (.d-pendiente). probar.sh ≈ 16 min (open test 11 min); probar-vigia.sh tests the watchdog against a fake RunPod API. Pending: the real RunPod session to fill step 6.


**IA Privada station 4 «Gateway de modelos» live 2026-11-30** (fase 12 of plan-ia-privada; main 31b6108). Kit kits/ia-privada-gateway uses a venv (`python`, requirements: litellm[proxy,extra_proxy]==1.111.0 + prisma==0.11.0) + Docker Postgres; learner writes gateway.env, config.yaml, cuota.env, pipeline/claves.py (virtual keys open-webui/sonda/pruebas + budget «abogada»), reparto.py (60 q at 0.21/s, simple-shuffle vs least-busy) and respaldo.py (drill: copy down, all down, sonda). Tools: mundo/motores.py (4 vLLM-dojo motors + Postgres), gateway.py, preguntar.py (an abogada via X-OpenWebUI-User-Id), reiniciar.py (also drops the DB). 10 checks, 6 faults (cuota-de-la-ficha, respaldo-a-internet, maestra-en-webui, copia-caida, registro-con-texto, timeout-corto with request_timeout 10 → 408 after ≈ 65 s). probar.sh ≈ 25 min, probar-fallas.sh ≈ 11 min (each config fault restarts LiteLLM ≈ 55 s). Gotcha: bash reads scripts incrementally — editing probar.sh while it runs broke a run.

**IA Privada stations 5–6 live 2026-12-01** (fase 21 of plan-ia-privada; main 2700a12). Despacho en miniatura on the Mac: llama-server chat-grande Qwen3 1.7B :8101, chat-chico 0.6B :8104, juez Qwen3 4B :8105, LiteLLM 1.111.0 :4000, Postgres container `dojo-despacho-pg` :5434, RAG API :9932, all inside a no-egress zone (macOS `sandbox-exec` profile + a Python `sitecustomize` that logs attempts; LiteLLM's cost-map fetch is Rust and only the OS wall/`log show` sees it). Station 5 (kits/ia-privada-rag): learner writes gateway.env/yaml, claves.py, despacho.py (Qwen3 tokenizer, window = min max_input_tokens over the key's models, salted/peppered user id), medir.py (`cache_prompt:false`), inventario.py, respaldo.py; 10 checks, 6 faults; gateway overhead +69.9 ms median vs ficha ≈ 20 ms. Station 6 (kits/ia-privada-evals): RAG 9 base corrida `rag9` shipped as mundo/entrada/corrida-rag9 (folder can't be named `corridas`: build.mjs excludes it), judge behind the gateway without fallback, guardas_red.py (per-tool telemetry values: RAGAS only `true`), reglas red/modelo/citas; judge false pass 15.8 % > kit cap 10 % → written `juez.excepcion_dojo`; exam of 1.7B vs rag9 BLOCKS by `citas` (27/37 uncited) though accuracy 38→43/51. Vercel gotcha hit again: the push's last commit must touch apps/taller-ai or the build is skipped (now in the Dojo README).

**IA Privada station 7 «Observabilidad y fallas» live 2026-12-01** (fase 22; main bfce49a). Kit kits/ia-privada-observabilidad (venv: litellm 1.111.0 + prisma 0.11.0 + **prometheus_client** — LiteLLM won't start with the prometheus callback without it). `mundo/despacho.py arrancar` = compose project `dojo-observabilidad` (Prometheus 3.16.0 :9972, Alertmanager 0.35.1 :9973, blackbox 0.29.1 :9974, Postgres :5436) + 3 vLLM-dojo replicas :8201–8203 (simulator gained `--custom-histogram-buckets`) + llama-server chico :8104 `--metrics` + LiteLLM :4000 + buzón :9975 (webhooks /ahora /manana /latido, dead man's switch 180 s) + servicio :9976 (PRUEBA-0001/GIRASOL-7, X-Persona) + tráfico 0.03/s. Learner writes gateway.yaml metrics, observabilidad/{prometheus,reglas,pruebas,alertmanager,blackbox}.yml, pipeline/simulacro.py, pipeline/elegir.py, gpu.env. 13 checks (ocultas = 15 promtool scenarios on ALERTS via promql_expr_test), 6 faults. Gotchas: docker pull hangs on the macOS keychain → kit-local DOCKER_CONFIG; LiteLLM /metrics needs an admin role → Prometheus key = user with role proxy_admin_viewer; /metrics 307 → /metrics/; llama-server requires the key on /metrics; the sonda key has rpm 5 — never hammer `verificar.py sonda` in loops (429 → probe fails); AM latido every ≈ 2 min with repeat=group_interval=1m; with Prometheus stopped AM keeps sending the latido until EndsAt (4 × 1 min) → SIN LATIDO ≈ 5–6 min. Kit root must NOT contain esqueleto copies (build adds them → duplicate zip entries). check.mjs fails on long unbreakable tokens in falla text at 375 px. probar.sh ≈ 30 min, probar-fallas.sh ≈ 45 min.
