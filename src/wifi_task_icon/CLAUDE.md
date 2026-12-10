<!-- harness-generated: 0.3.0 sha=2bdb3ee4baa80348 -->
# src/wifi_task_icon

Tray icon (GTK/AppIndicator) that measures the Wi-Fi AP in use and its neighbours via `nmcli`/`iw`/`ping`.

- Owns: `src/wifi_task_icon/**`
- Imports today (read by hand, not checked by a gate): `app` → `network`, `history`, `icons`; `history` → `network`.
  `network` only does subprocess and parsing — it is what the tests cover; keep it free of GTK
- Never imports: no direction rule is verifiable here yet
