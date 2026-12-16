# Contributing

Thank you for improving the Jayalakshmi Silks Customer Experience Portal.

## Before starting

- Read `README.md`, `docs/DEVELOPMENT.md` and `docs/ARCHITECTURE.md`.
- Check open issues and pull requests to avoid duplicating work.
- Confirm the requested behaviour and acceptance criteria.
- Use synthetic data and a disposable PostgreSQL database.

## Branch and pull request process

1. Branch from the latest `main`.
2. Keep each pull request focused on one coherent change.
3. Include a clear problem statement, implementation summary, test evidence, data/security impact and documentation updates.
4. Run the validation commands in `docs/DEVELOPMENT.md`.
5. Confirm GitHub Actions succeeds.
6. Request review before merging.

Suggested branch names:

- `feature/<short-description>`
- `fix/<short-description>`
- `docs/<short-description>`
- `security/<short-description>`
- `chore/<short-description>`

## Code expectations

- Prefer small, readable functions and descriptive names.
- Add comments to explain intent, safety boundaries and non-obvious decisions; do not narrate every line.
- Validate all untrusted input.
- Use parameterised SQL.
- Keep authentication and authorisation checks explicit.
- Avoid logging credentials, session tokens or customer personal data.
- Preserve backward compatibility for public showroom paths unless a migration is planned.
- Do not add a dependency without explaining why it is needed and checking its maintenance/security posture.

## Tests and documentation

Every behaviour change should include an appropriate regression test or an explicit explanation of how it was verified. Update the API/event/database/deployment documentation affected by the change. Never mark a roadmap item complete solely because code was written.

## Data and secrets

Never commit `.env`, API keys, passwords, session tokens, customer exports, database dumps, screenshots containing personal data, TLS material or production logs. The smoke test writes records; run it only in a disposable environment.
