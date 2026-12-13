# Security

## Threat model

`natural-type serve` turns HTTP requests into keystrokes on the host. Anyone
who can call the API can type anything into the focused window, for example
commands into a terminal. Treat access to the server like access to the
host's keyboard.

## Safeguards

- **Authentication is on by default.** Every API call except `health` needs
  `Authorization: Bearer <token>`. Without `--token` or
  `NATURAL_TYPE_TOKEN`, a random 128-bit token is generated at start-up.
  Tokens are compared in constant time.
- `--no-auth` exists for isolated test setups and prints a warning.
- The UI receives the token in the URL fragment (`#token=…`), which browsers
  never send to the server or put in logs; the page stores it in
  `localStorage` and removes it from the address bar.
- **Esc on the host** cancels the running job.
- Request size is bounded (100 000 characters).

## Recommendations

- Use the server on trusted private networks only; never forward its port to
  the internet.
- Use a long random token; rotate it if it may have leaked.
- Traffic is plain HTTP. On a shared network, someone sniffing traffic can see
  the token and text. Put the server behind a TLS reverse proxy (Caddy,
  nginx) or a VPN such as WireGuard/Tailscale if that matters.
- Bind to a specific interface with `--host` instead of `0.0.0.0` when the
  host has several networks.
- Stop the server when not in use.

## Reporting a vulnerability

Please open a private security advisory on GitHub
(*Security → Report a vulnerability*) rather than a public issue.
