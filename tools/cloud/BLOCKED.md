# Blocked hosts

One line per host a lane needed and could not reach. Append only.

- 2026-12-24, lane S1: `download.geofabrik.de` (OpenStreetMap regional extracts, the source of lift ways with their pylon nodes, stations, pistes and snow guns). The proxy accepts the CONNECT (HTTP 200) and the tunnel is then reset during the TLS handshake after about 9 s, on every one of 5 tries spread over the session (`curl: (35) Recv failure: Connection reset by peer`; proxy reason `ws_closed_mid_exchange`). The seven other S1 hosts of `ENVIRONMENT.md` answer. Not routed around: S1 built the OpenStreetMap path against hand-made fixtures and ran the real index from OpenSkiData, the registry and BD TOPO only.
