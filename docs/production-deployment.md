# Production deployment — jsplserver

Last updated: 14 December 2026.

## Public access

The production portal is available at:

- `https://feedback.jayalakshmi.in`

Users do not need to enter port 3004. The browser connects to HTTPS on port 443; Mailcow Nginx forwards traffic to the application.

## Server deployment

- Host: `jsplserver`
- Repository checkout: `/mnt/storage/appdata/jayalakshmi-customer-experience`
- Compose service: `customer-experience`
- Container: `jayalakshmi-customer-experience`
- Host port: `3004`
- Container port: `8000`
- Database: named Docker volume `customer_experience_data`
- Health: `/api/health`
- Public base URL: `https://feedback.jayalakshmi.in`

## Reverse-proxy path

```text
Customer browser
  -> HTTPS feedback.jayalakshmi.in:443
  -> Mailcow Nginx
  -> http://172.22.1.1:3004
  -> Docker published port 3004:8000
  -> customer-experience container
```

The proxy is configured in the server's Mailcow checkout at:

`/opt/mailcow-dockerized/data/conf/nginx/feedback.conf`

The upstream uses the Docker host gateway address rather than a container IP, avoiding dependence on a container's dynamically assigned address.

## Certificate

Mailcow manages the TLS certificate used by Nginx. The hostname `feedback.jayalakshmi.in` is included in `ADDITIONAL_SAN` in Mailcow's `mailcow.conf`. ACME DNS challenge is disabled and HTTP-01 validation is used. This provides a trusted certificate for the named hostname; it is not a wildcard certificate.

When changing Mailcow Compose configuration, a plain restart may not apply changed environment/configuration values. The ACME service was recreated to apply the updated hostname list. Review ACME logs and verify the certificate SANs after any future hostname change.

## Verification

```bash
# Public application health over HTTPS
curl -fsS https://feedback.jayalakshmi.in/api/health

# Direct application health on the server
curl -fsS http://127.0.0.1:3004/api/health

# Compose state
sudo docker compose ps

# Application logs
sudo docker compose logs --tail=100 customer-experience
```

## Data preservation

The SQLite database is stored in Docker named volume `customer_experience_data`. Routine updates must preserve this volume. Never use `docker compose down -v`, `docker volume prune`, or a reset script as part of an ordinary deployment update. Follow the README's safe update and explicit destructive-reset procedures.

Do not commit production `.env`, admin credentials, customer feedback records, database files, TLS private keys or Mailcow secrets.
