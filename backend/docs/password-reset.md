# Administrator password reset

The backend exposes password-reset request and completion endpoints, but does
not send production email yet.

- `POST /api/v1/admin/auth/password/forgot` accepts an email address and always
  returns the same generic response.
- `POST /api/v1/admin/auth/password/reset` accepts a reset token and a new
  password. The token is single-use and expires after
  `ADMIN_PASSWORD_RESET_TOKEN_TTL_MINUTES` (20 minutes by default).

Reset tokens are generated with cryptographically secure randomness and only
their lowercase SHA-256 hashes are stored in
`admin_password_reset_tokens`. The raw token is placed in the URL fragment,
not the query string, and is never returned by the API or written to logs.

Successful reset consumes the token, updates the Argon2id password hash,
revokes all administrator sessions, and records a redacted audit event in one
transaction. Invalid, expired, used, revoked, inactive-account, and reused
password cases use a generic failure response.

The default email provider is a safe no-op provider. A real provider adapter,
verified sender domain, secret-management configuration, delivery monitoring,
and frontend reset page must be approved and configured separately. No email
is claimed to have been sent while the no-op provider is active.

IP/email request throttling is not implemented in the current backend. It is a
required production control before enabling public password-reset traffic.
