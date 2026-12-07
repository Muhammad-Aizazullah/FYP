# Email Delivery and Deployment Configuration

EyeSecure sends account invitation and password reset emails through SMTP. Email delivery is implemented in the backend; a real SMTP provider and verified sender domain must be configured before production use.

## Backend email flows

- User invitations: `POST /api/users/invitations`. In production, the invitation link is sent by email and is not returned in the API response.
- Password reset requests: `POST /api/auth/forgot-password`. The API returns the same generic message whether or not an eligible account exists.
- Password reset confirmation: `POST /api/auth/reset-password`. Reset tokens are single-use, expire after 30 minutes, and are stored as SHA-256 hashes.

## Required environment variables

Configure these values in the backend deployment environment. Do not commit real credentials to Git.

| Variable | Purpose |
| --- | --- |
| `SMTP_HOST` | SMTP server hostname from the email provider |
| `SMTP_PORT` | SMTP submission port; the backend uses STARTTLS |
| `SMTP_USERNAME` | SMTP account username |
| `SMTP_PASSWORD` | SMTP account password or provider-generated app password |
| `SMTP_FROM_EMAIL` | Verified sender address |
| `FRONTEND_ORIGIN` | Public frontend base URL used to build invitation and reset links |

The default SMTP port is `587`. The configured provider must support STARTTLS. Use the provider's documented host, port, username, and app-password requirements.

## Sender-domain verification

Before sending production email, verify the sender domain with the selected provider and publish the DNS records it supplies. This commonly includes SPF and DKIM records; configure DMARC as well to establish a domain-level email authentication policy. DNS values are provider-specific and must not be guessed.

## Production verification checklist

1. Set all SMTP variables in the production backend environment.
2. Set `FRONTEND_ORIGIN` to the real HTTPS frontend origin.
3. Confirm the sender address/domain is verified by the SMTP provider.
4. Send a real invitation to a controlled test mailbox and complete the invitation flow.
5. Request a password reset for a controlled test account and complete the reset flow.
6. Confirm expired and previously used reset links are rejected.
7. Confirm SMTP credentials are absent from API responses, logs, and the Git repository.

The System Settings API reports whether the minimum SMTP configuration is present. It never returns SMTP credentials. The application readiness endpoint checks database connectivity and storage writability; SMTP delivery is verified separately by sending test messages.

## Health endpoints

- `GET /health`: liveness check. It confirms that the API process responds.
- `GET /health/ready`: readiness check. It returns HTTP 200 only when the database is reachable and the configured storage directory is writable; otherwise it returns HTTP 503.
