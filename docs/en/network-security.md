# Network security and DNS

[Project home](../../README.md) · [English](../en/network-security.md) · [Українська](../uk/network-security.md)

The owner reports a Xiaomi AX3000T with OpenWrt, an isolated IoT VLAN, dnsmasq, AdBlock Fast with OISD Big, and Cloudflare and Quad9 DoH through HTTPS DNS Proxy. Historical Force DNS redirected IoT TCP/UDP 53 to the router. DNS Guard blocked external classic DNS and port 853, with additional Xiaomi-specific nftables IP rules. These details are historical. The original router evidence and OpenWrt version were unavailable for R01.

| Owner-reported observation | Interpretation and repeat check |
| --- | --- |
| AdBlock Fast 1.2.4-r4, 214018 blocked domains, active HTTPS DNS Proxy instances | Check current service versions, list age, counts, enabled instances and dnsmasq handoff. Totals vary by inputs and date. |
| Port 53 interception and 279 matched packets | Inspect interface, address family, transport and rule counters while generating an authorized test from the same VLAN. |
| Port 853 blocked; historical Xiaomi destination block had 538 matched packets | Check placement and IPv4/IPv6 coverage, including UDP 853 if relevant. Revalidate historical address ownership and purpose before reuse. Counters do not attribute a flow to an app. |
| `googleads.g.doubleclick.net` and `firebaselogging.googleapis.com` gave NXDOMAIN, `youtube.com` resolved | Repeat both A and AAAA queries against the intended resolver and test real playback. Expected block responses depend on resolver policy. |
| Android Private DNS mode/specifier `null / null` | No stored override in those keys at that observation. Automatic Private DNS behavior remains possible. Check Android networking service availability and observe resolver traffic where authorized. |

From a trusted test host on the TV VLAN, substitute your actual router resolver locally. Inspect DNS state over ADB with `network --serial "$TV_SERIAL"`. The command reports Private DNS mode, whether a provider hostname is configured, selected Android services, and route counts and default-route presence. For a detailed route or resolver diagnosis, redirect raw ADB output to a private file.

```bash
ROUTER_DNS=192.0.2.1
for name in googleads.g.doubleclick.net firebaselogging.googleapis.com youtube.com; do
  dig @"$ROUTER_DNS" "$name" A +timeout=2 +tries=1
  dig @"$ROUTER_DNS" "$name" AAAA +timeout=2 +tries=1
done
```

On an authorized read-only OpenWrt session, inspect `ubus call service list`, `nft -a list ruleset` and the DNS settings locally. Use a same-VLAN client and a resolver you are authorized to test for TCP and UDP redirection, plus router-side counters. Compare IPv4 and IPv6, review the expected router-output policy and check DNS fallback during maintenance. Keep traffic and topology private. DNS blocking does not guarantee telemetry suppression or block YouTube video ads. Port 53/853 controls do not cover all DoH over HTTPS, including TLS and QUIC on 443. See the [sanitized OpenWrt example](../../openwrt/README.md) and [privacy workflow](privacy.md). [OpenWrt HTTPS DNS Proxy](https://github.com/openwrt/packages/tree/master/net/https-dns-proxy)

Android’s automatic Private DNS can fall back to plaintext when encryption is unavailable. An explicitly configured provider hostname typically requires successful DNS over TLS validation and can break name resolution if port 853 or the provider is blocked. Router DoH protects the resolver’s upstream leg. Clients can still bypass router filtering through their own DoH, other tunnels or direct IP connections. Historical IP blocks can overblock shared destinations as addresses change.
