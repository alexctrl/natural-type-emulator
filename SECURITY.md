# Security

## Threat model

`natural-type serve` turns HTTP requests into keystrokes on the host. Anyone
who can call the API can type anything into the focused window, for example
commands into a terminal. Treat access to the server like access to the
host's keyboard.

## Safeguards

- **Authentication is opt-in.** By default the server is open to anyone on
  the network, which suits a trusted home LAN. With `--token` or
  `NATURAL_TYPE_TOKEN`, every API call except `health` needs
  `Authorization: Bearer <token>`, compared in constant time.
- The UI receives the token in the URL fragment (`#token=…`), which browsers
  never send to the server or put in logs; the page stores it in
  `localStorage` and removes it from the address bar.
- **Esc on the host** cancels the running job.
- Request size is bounded (100 000 characters).

## Recommendations

- Use the server on trusted private networks only; never forward its port to
  the internet.
- On any network you don't fully trust, start the server with a long random
  token; rotate it if it may have leaked.
- Traffic is plain HTTP. On a shared network, someone sniffing traffic can see
  the token and text. Put the server behind a TLS reverse proxy (Caddy,
  nginx) or a VPN such as WireGuard/Tailscale if that matters.
- Bind to a specific interface with `--host` instead of `0.0.0.0` when the
  host has several networks.
- Stop the server when not in use.

## Reporting a vulnerability

Please open a private security advisory on GitHub
(*Security → Report a vulnerability*) rather than a public issue.
