# LARE implementation plan

## Definition of done

- [x] Establish the existing repository baseline and record its limits.
- [x] Document project purpose, scope, safety limits, and prioritized milestones.
- [x] Implement a validated station-observation model.
- [x] Implement a transparent, configurable heuristic scoring engine with missing-data handling.
- [x] Provide a JSON CLI and bounded local HTTP API.
- [x] Add meaningful unit and HTTP integration coverage.
- [x] Add package metadata, environment example, ignore rules, and container configuration.
- [x] Add CI for supported Python versions.
- [x] Document setup, use, configuration, architecture, model assumptions, and troubleshooting.
- [x] Run local compile, test, and wheel-build checks; review the reconstructed-worktree diff and scan for secrets.
- [ ] Verify GitHub Actions after publishing.
- [ ] Verify a fresh GitHub checkout can install, build, test, and run using only the README.
- [ ] Create a release tag if supported and deploy only if an existing deployment target and credentials are available.

## Prioritized milestones

1. **Core domain**: strict input validation, explicit model configuration, factor scoring, coverage checks, and result serialization.
2. **Interfaces**: CLI and local HTTP API with request limits and safe error handling.
3. **Verification**: unit tests, edge cases, and an HTTP integration test.
4. **Delivery**: package metadata, CI, Dockerfile, complete project documentation, and progress/changelog records.
5. **Release gate**: fresh-checkout verification, CI confirmation, and release tagging only after validation.

## Decisions and scope

- Keep the runtime standard-library-only to avoid unnecessary network dependencies.
- Treat the model as a transparent heuristic screening index, not a trained predictor or validated warning threshold system.
- Return **INSUFFICIENT_DATA** when input coverage is below the configured minimum rather than presenting an under-supported score.
- Bind the server to loopback by default; do not expose an unauthenticated endpoint as a public service.
- Do not add sensor integrations, external datasets, map layers, automatic alerts, user accounts, or claims of predictive accuracy without requirements and validated data.
