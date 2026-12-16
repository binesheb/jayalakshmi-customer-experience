# Security Policy

## Reporting

Do not publish exploitable vulnerability details in public issues. Use GitHub private vulnerability reporting when enabled, or contact the repository maintainers privately.

Include the affected commit/version, deployment mode, impact, reproduction steps, and a minimal proof of concept. Do not attach real customer data, credentials, production database files, or unredacted logs.

## Security invariants

- No shared or hard-coded administrator password.
- First-run administrator credentials must be unique and high entropy.
- Passwords are stored as salted PBKDF2-HMAC-SHA256 hashes; plaintext credentials must not be logged.
- Existing administrator credentials and customer data must survive ordinary upgrades.
- Destructive reset operations require explicit confirmation and a protected pre-reset backup.
- Production traffic must terminate at an authenticated HTTPS reverse proxy.
- Customer feedback, phone numbers, internal notes, and uploaded branding data are sensitive business information.
- Secrets belong in protected deployment configuration, never source control.

## Verification status

This policy describes required controls. It is not a certification or a claim that every control has been independently verified. See [ROADMAP.md](ROADMAP.md) for open verification work.
