# Administrator password reset

The admin account signs in with the email in `ADMIN_EMAIL` and the password in
`ADMIN_PASSWORD` (or a later password set from the admin panel).

- `POST /api/v1/admin/auth/password/forgot` accepts an email address and always
  returns the same generic response.
- `POST /api/v1/admin/auth/password/reset` accepts a reset token and a new
  password. The token is single-use and expires after
  `ADMIN_PASSWORD_RESET_TOKEN_TTL_MINUTES` (20 minutes by default).

Reset tokens are generated with cryptographically secure randomness and only
their SHA-256 hashes are stored. The raw token is placed in the URL fragment
(`ADMIN_PASSWORD_RESET_FRONTEND_URL#token=...`) and is never returned by the API.

When `SMTP_HOST` and `SMTP_FROM` are set, the backend sends the reset email
through generic SMTP. This works with providers reachable from mainland China,
including Alibaba Cloud DirectMail, 163 Mail, and QQ Mail. Use SSL on port 465
unless the provider documents STARTTLS on port 587.

If SMTP is not configured, the forgot-password endpoint still returns the
generic success message, but no email is sent.

Successful reset consumes the token, updates the Argon2id password hash,
revokes all administrator sessions, and records a redacted audit event.
