#!/usr/bin/env python3
"""Apply DHCP v2 BOOTP broadcast handling and per-DHCP RX delivery counters."""
import os
import pathlib
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: SalsaDS-WiFi-DHCP-Server-v2-apply.py SOURCE_ROOT")

root = pathlib.Path(sys.argv[1])

def replace_once(rel, old, new):
    path = root / rel
    if not path.is_file():
        raise SystemExit(f"missing target file: {path}")
    content = path.read_text(encoding="utf-8")
    count = content.count(old)
    if count != 1:
        raise SystemExit(f"{rel}: expected one exact match, found {count}: {old[:100]!r}")
    path.write_text(content.replace(old, new, 1), encoding="utf-8", newline="\n")
    print(f"DHCP v2 updated: {rel}")

replace_once(
    "src/core/nds.h",
    "\tuint8_t reply_wait;\n\tuint16_t dhcp_ip_id;\n",
    "\tuint8_t reply_wait, reply_is_dhcp;\n\tuint16_t dhcp_ip_id;\n",
)
replace_once(
    "src/core/nds.h",
    "\tuint32_t n_dhcp_rx, n_dhcp_offer, n_dhcp_ack, n_dhcp_nak, n_dhcp_bad;\n",
    "\tuint32_t n_dhcp_rx, n_dhcp_offer, n_dhcp_ack, n_dhcp_nak, n_dhcp_bad;\n"
    "\tuint32_t n_reply_rx_enqueued, n_reply_rx_drop, n_reply_rx_disabled;\n"
    "\tuint32_t n_dhcp_reply_rx_enqueued, n_dhcp_reply_rx_drop, n_dhcp_reply_rx_disabled;\n",
)
replace_once(
    "src/core/wifi.c",
    "\tuint8_t *ip, *udp, *bootp, *opt;\n"
    "\tconst unsigned frame_len = 24u + 8u + 20u + 8u + 300u;\n"
    "\tconst uint32_t server = 0xC0A80001u, lease = 0xC0A80002u;\n",
    "\tuint8_t *ip, *udp, *bootp, *opt;\n"
    "\tconst unsigned frame_len = 24u + 8u + 20u + 8u + 300u;\n"
    "\tconst uint32_t server = 0xC0A80001u, lease = 0xC0A80002u;\n"
    "\tuint16_t bootp_flags;\n"
    "\tint broadcast;\n",
)
replace_once(
    "src/core/wifi.c",
    "\tif (request_len < 240u || frame_len > 512u)\n"
    "\t\treturn 0;\n"
    "\tmemset(r, 0, frame_len);\n"
    "\tr[0] = 0x08; r[1] = 0x02; /* Data, FromDS */\n"
    "\tmemcpy(r + 4, client, 6);\n",
    "\tif (request_len < 240u || frame_len > 512u)\n"
    "\t\treturn 0;\n"
    "\tbootp_flags = ap_be16(request + 10);\n"
    "\tbroadcast = (bootp_flags & 0x8000u) != 0 || reply_type == 6u;\n"
    "\tmemset(r, 0, frame_len);\n"
    "\tr[0] = 0x08; r[1] = 0x02; /* Data, FromDS */\n"
    "\tif (broadcast)\n"
    "\t\tmemset(r + 4, 0xFF, 6);\n"
    "\telse\n"
    "\t\tmemcpy(r + 4, client, 6);\n",
)
replace_once(
    "src/core/wifi.c",
    "\tap_put32(ip + 16, 0xFFFFFFFFu);\n",
    "\tap_put32(ip + 16, broadcast ? 0xFFFFFFFFu : lease);\n",
)
replace_once(
    "src/core/wifi.c",
    "\t\tw->reply_len = (uint16_t)n;\n"
    "\t\tw->reply_wait = 3;\n"
    "\t\tif (reply_type == 2u) w->n_dhcp_offer++;\n",
    "\t\tw->reply_len = (uint16_t)n;\n"
    "\t\tw->reply_wait = 3;\n"
    "\t\tw->reply_is_dhcp = 1;\n"
    "\t\tif (reply_type == 2u) w->n_dhcp_offer++;\n",
)
replace_once(
    "src/core/wifi.c",
    "\tw->reply_len = (uint16_t)n;\n\tw->reply_wait = 3;\n}\n",
    "\tw->reply_len = (uint16_t)n;\n\tw->reply_wait = 3;\n\tw->reply_is_dhcp = 0;\n}\n",
)
replace_once(
    "src/core/wifi.c",
    "\t\t\tw->n_reply++;\n"
    "\t\t\treceive(n, w->reply, w->reply_len);\n"
    "\t\t\tw->reply_len = 0;\n",
    "\t\t\tw->n_reply++; /* respuesta programada; no implica entrega al RX */\n"
    "\t\t\tif (!(reg(w, 0x030) & 0x8000u)) {\n"
    "\t\t\t\tw->n_reply_rx_disabled++;\n"
    "\t\t\t\tif (w->reply_is_dhcp) w->n_dhcp_reply_rx_disabled++;\n"
    "\t\t\t} else {\n"
    "\t\t\t\tconst uint32_t drops_before = w->n_drop;\n"
    "\t\t\t\treceive(n, w->reply, w->reply_len);\n"
    "\t\t\t\tif (w->n_drop != drops_before) {\n"
    "\t\t\t\t\tw->n_reply_rx_drop++;\n"
    "\t\t\t\t\tif (w->reply_is_dhcp) w->n_dhcp_reply_rx_drop++;\n"
    "\t\t\t\t} else {\n"
    "\t\t\t\t\tw->n_reply_rx_enqueued++;\n"
    "\t\t\t\t\tif (w->reply_is_dhcp) w->n_dhcp_reply_rx_enqueued++;\n"
    "\t\t\t\t}\n"
    "\t\t\t}\n"
    "\t\t\tw->reply_is_dhcp = 0;\n"
    "\t\t\tw->reply_len = 0;\n",
)
run_id = os.environ.get("GITHUB_RUN_ID", "local")
log_tag = f"dhcpv2-{run_id}"
replace_once(
    "tests/phase1/nucleo/main.c",
    '\tsalsads_log_init_banner("nucleo", banner);',
    f'\tsalsads_log_init_banner("{log_tag}", banner);',
)

replace_once(
    "tests/phase1/nucleo/main.c",
    "\tsalsads_log(\"wifi: DHCP rx=%u offer=%u ack=%u nak=%u malformed=%u\",\n"
    "\t\t    (unsigned)w->n_dhcp_rx, (unsigned)w->n_dhcp_offer, (unsigned)w->n_dhcp_ack,\n"
    "\t\t    (unsigned)w->n_dhcp_nak, (unsigned)w->n_dhcp_bad);\n",
    "\tsalsads_log(\"wifi: DHCP rx=%u offer=%u ack=%u nak=%u malformed=%u\",\n"
    "\t\t    (unsigned)w->n_dhcp_rx, (unsigned)w->n_dhcp_offer, (unsigned)w->n_dhcp_ack,\n"
    "\t\t    (unsigned)w->n_dhcp_nak, (unsigned)w->n_dhcp_bad);\n"
    "\tsalsads_log(\"wifi: reply scheduled=%u rx_enqueued=%u rx_drop=%u rx_disabled=%u\",\n"
    "\t\t    (unsigned)w->n_reply, (unsigned)w->n_reply_rx_enqueued,\n"
    "\t\t    (unsigned)w->n_reply_rx_drop, (unsigned)w->n_reply_rx_disabled);\n"
    "\tsalsads_log(\"wifi: DHCP reply rx_enqueued=%u rx_drop=%u rx_disabled=%u\",\n"
    "\t\t    (unsigned)w->n_dhcp_reply_rx_enqueued, (unsigned)w->n_dhcp_reply_rx_drop,\n"
    "\t\t    (unsigned)w->n_dhcp_reply_rx_disabled);\n",
)
print("DHCP v2 exact-context application complete.")
