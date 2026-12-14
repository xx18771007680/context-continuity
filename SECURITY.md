# Security policy

## Supported versions

Security fixes currently target the latest release on the `main` branch.

## Reporting a vulnerability

Do not open a public issue for credentials, private data exposure, path traversal, tamper-check bypasses, or unsafe recovery behavior. Use GitHub private vulnerability reporting when available.

Reports should include the affected version, a minimal reproduction, impact, and any suggested mitigation. Never include real credentials, customer data, private prompts, or raw transcripts.

## Security boundaries

- Checkpoints are local files, not a secret store.
- Common credential-shaped text is rejected, but this is not a complete data-loss-prevention system.
- Hash manifests detect accidental or unauthorized file changes; they are not digital signatures.
- Recovery state remains untrusted until validation succeeds.
