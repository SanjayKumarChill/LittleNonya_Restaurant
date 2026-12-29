# Administrator password reset

The admin account signs in with the email in `ADMIN_EMAIL` and the password in
`ADMIN_PASSWORD` (or a later password set from the admin panel). The confirmed
admin email is `yorkyork9898@163.com`.

- `POST /api/v1/admin/auth/password/forgot` accepts an email address and always
  returns the same generic response.
- `POST /api/v1/admin/auth/password/reset` accepts a reset token and a new
  password. The token is single-use and expires after
  `ADMIN_PASSWORD_RESET_TOKEN_TTL_MINUTES` (20 minutes by default).

Reset tokens are generated with cryptographically secure randomness and only
their SHA-256 hashes are stored. The raw token is placed in the URL fragment
(`ADMIN_PASSWORD_RESET_FRONTEND_URL#token=...`) and is never returned by the API.

When `SMTP_HOST` and `SMTP_FROM` are set, the backend sends the reset email
through SMTP. For 163 Mail use:

- `SMTP_HOST=smtp.163.com`
- `SMTP_PORT=465`
- `SMTP_USE_SSL=true`
- `SMTP_USE_TLS=false`
- `SMTP_USERNAME=yorkyork9898@163.com`
- `SMTP_FROM=yorkyork9898@163.com`
- `SMTP_PASSWORD` = the 163 authorization code (授权码), not the mailbox password

Do not commit the authorization code.

If SMTP is not configured, the forgot-password endpoint still returns the
generic success message, but no email is sent.

Successful reset consumes the token, updates the Argon2id password hash,
revokes all administrator sessions, and records a redacted audit event.
