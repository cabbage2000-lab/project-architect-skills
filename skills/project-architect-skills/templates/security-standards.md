# Security Standards

## Configuration and Secrets

- Never open, search, or load configuration files that may contain secrets, including .env, .env.local, and production credential files. Exclude them from bulk searches, diffs, history, and tool inputs.
- Read ordinary project configuration and confirmed sanitized examples such as .env.example only as needed. Check paths and documentation before opening files. If unsure, skip the file and request a redacted example.
- Never request or retrieve real API keys, tokens, passwords, private keys, or other credentials. Do not dump environment variables or inspect logs for secret values.
- Never print, log, store, commit, or share secret values. Use variable names and placeholders. If a secret appears unexpectedly, report only its type and location.
