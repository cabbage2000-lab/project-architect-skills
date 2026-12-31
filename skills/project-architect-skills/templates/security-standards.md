# Security Standards

## Configuration and Secrets

- Never open or process configuration that may contain secrets, even through tools.
- Use ordinary configuration and examples verified to be free of secrets. Skip files when unsure.
- Never request or retrieve real credentials. Use variable names and placeholders.
- Never record or disclose secrets. Report only their type and location.

## API Security

- Return only the fields needed for the operation and authorized for the caller.
- Keep passwords, tokens, and other credentials out of URLs, logs, and error messages. Mask personal data unless the full value is needed and authorized.
- Encrypt credentials and other sensitive data in transit.
- Require authentication unless the API contract explicitly allows anonymous access.
- Check permissions, resource ownership, and tenant boundaries on the server for each operation.
- Verify request signatures where required by the API contract, including for third-party callbacks. Reject missing or invalid signatures before running business logic.
