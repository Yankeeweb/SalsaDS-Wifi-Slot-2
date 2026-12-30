#!/usr/bin/env python3
"""Add an isolated PS3 UDP loopback diagnostic and give this build a unique log tag."""
import os
import pathlib
import re
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: SalsaDS-Shared-Network-UDP-v1-apply.py SOURCE_ROOT")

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
    print(f"Shared network UDP v1 updated: {rel}")

replace_once(
    "src/platform/ps3/nettest.c",
    '#include <curl/curl.h>\n',
    '#include <curl/curl.h>\n#include <arpa/inet.h>\n#include <net/net.h>\n#include <sys/time.h>\n',
)

udp = r'''
/* Prueba aislada de sockets UDP locales: no toca la interfaz Wi-Fi DS. */
static void udp_loopback(void)
{
	static const char payload[] = "SALSADS-UDP-LOOPBACK-V1";
	char received[64];
	struct sockaddr_in local, from;
	socklen_t local_len = sizeof local, from_len = sizeof from;
	struct timeval timeout = { 2, 0 };
	int sock = -1;
	ssize_t sent, got;

	sock = netSocket(AF_INET, SOCK_DGRAM, IPPROTO_UDP);
	if (sock < 0) {
		salsads_log("red-udp: FAIL netSocket=%d", sock);
		return;
	}
	memset(&local, 0, sizeof local);
	local.sin_family = AF_INET;
	local.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
	local.sin_port = 0;
	if (netBind(sock, (const struct sockaddr *)&local, sizeof local) < 0 ||
	    netGetSockName(sock, (struct sockaddr *)&local, &local_len) < 0) {
		salsads_log("red-udp: FAIL bind/getsockname");
		netClose(sock);
		return;
	}
	if (netSetSockOpt(sock, SOL_SOCKET, SO_RCVTIMEO, &timeout, sizeof timeout) < 0) {
		salsads_log("red-udp: FAIL SO_RCVTIMEO");
		netClose(sock);
		return;
	}
	sent = netSendTo(sock, payload, sizeof payload, 0,
			 (const struct sockaddr *)&local, sizeof local);
	if (sent != (ssize_t)sizeof payload) {
		salsads_log("red-udp: FAIL send=%d expected=%u", (int)sent, (unsigned)sizeof payload);
		netClose(sock);
		return;
	}
	memset(received, 0, sizeof received);
	memset(&from, 0, sizeof from);
	got = netRecvFrom(sock, received, sizeof received, 0,
			  (struct sockaddr *)&from, &from_len);
	if (got == (ssize_t)sizeof payload && !memcmp(received, payload, sizeof payload))
		salsads_log("red-udp: PASS loopback bytes=%u port=%u", (unsigned)got, (unsigned)ntohs(local.sin_port));
	else
		salsads_log("red-udp: FAIL recv=%d expected=%u", (int)got, (unsigned)sizeof payload);
	netClose(sock);
}
'''
replace_once(
    "src/platform/ps3/nettest.c",
    "static size_t sink(char *p, size_t size, size_t n, void *f)\n",
    udp + "\nstatic size_t sink(char *p, size_t size, size_t n, void *f)\n",
)
replace_once(
    "src/platform/ps3/nettest.c",
    '\tsalsads_log("red: prueba de descarga HTTPS");\n',
    '\tsalsads_log("red: prueba de red compartida UDP v1");\n'
    '\tudp_loopback();\n'
    '\tsalsads_log("red: prueba de descarga HTTPS");\n',
)

main = root / "tests/phase1/nucleo/main.c"
content = main.read_text(encoding="utf-8")
matches = list(re.finditer(r'salsads_log_init_banner\("dhcpv2-[^"]+", banner\);', content))
if len(matches) != 1:
    raise SystemExit(f"main.c: expected one DHCP v2.1 unique log tag, found {len(matches)}")
run_id = os.environ.get("GITHUB_RUN_ID", "local")
content = re.sub(
    r'salsads_log_init_banner\("dhcpv2-[^"]+", banner\);',
    f'salsads_log_init_banner("sharednet-{run_id}", banner);',
    content,
    count=1,
)
main.write_text(content, encoding="utf-8", newline="\n")
print(f"Shared network UDP v1 log tag: sharednet-{run_id}")
print("Shared network UDP v1 application complete.")
