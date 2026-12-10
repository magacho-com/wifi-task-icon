<!-- harness-generated: 0.3.0 sha=2bdb3ee4baa80348 -->
# src/wifi_task_icon

Ícone de bandeja (GTK/AppIndicator) que mede o AP Wi-Fi em uso e os vizinhos via `nmcli`/`iw`/`ping`.

- Possui: `src/wifi_task_icon/**`
- Hoje importa (lido à mão, não verificado por gate): `app` → `rede`, `historico`, `icones`; `historico` → `rede`.
  `rede` só faz subprocess e parsing — é o que os testes cobrem; mantenha sem GTK
- Nunca importa: nenhuma regra de direção é verificável aqui ainda
