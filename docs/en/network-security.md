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

## R06 live observations

On 14 December 2026, the owner supplied read-only OpenWrt 25.12.6 output. dnsmasq and two HTTPS DNS Proxy instances were running. The proxy configuration named Cloudflare and Quad9. AdBlock Fast was installed and its configuration mentioned OISD. The exact loaded list, domain count, and dnsmasq-to-proxy path were unverified.

| Source | A and AAAA results |
| --- | --- |
| Router loopback, owner-operated | NXDOMAIN for `googleads.g.doubleclick.net` and `firebaselogging.googleapis.com`; answers for `youtube.com`. |
| Audit host outside the TV VLAN, querying both router addresses over UDP and TCP | Same result in all 24 queries. Public reference DNS returned records for all three names. |
| TV system resolver via ADB | Both test names failed to resolve, and `youtube.com` resolved. The TV probe did not expose per-family RCODE or the resolver path of an app. |

The router's active rules showed TCP/UDP 53 redirect and TCP/UDP 853 reject rules in IoT-named chains. Over 131 seconds, the IoT UDP 53 redirect gained 8 packets and 567 bytes. A second rule with the same delta may represent another stage of the same traffic. IoT TCP 53 and sampled 853 reject counters stayed flat. The legacy destination reject gained 38 packets and 2,280 bytes. These are rule-level totals. Device and address-family attribution require the full match conditions and synchronized per-device observations.

Nine TV socket snapshots across 120 seconds showed an established IPv4 TCP 5228 socket, IPv4 TCP 443 sockets in CLOSE-WAIT, and IPv4 UDP 443 peers in five samples. All observed public peers were in Google-published address ranges. TCP 5228 is consistent with documented Firebase Cloud Messaging transport. The sockets establish neither application identity nor payload purpose. The legacy destinations did not appear in TV snapshots. A rejected or short-lived flow may never appear there. TCP or UDP 443 alone cannot identify DoH or confirm QUIC. Private DNS keys remained `null / null`; the active link listed the expected router resolver, while the `dnsresolver` dump was unavailable under that service name. IPv6 forwarding and bypass remain unverified. [Google address ranges](https://www.gstatic.com/ipranges/goog.json), [Firebase network configuration](https://firebase.google.com/docs/cloud-messaging/network-configuration), [DoH specification](https://www.rfc-editor.org/rfc/rfc8484).

For follow-up, align router counter timestamps with a bounded TV-only metadata window and record workload, address family, transport, direction and scope. Count repeated appearances of a socket separately from new flows or packets. Prefer existing conntrack or header-only observations filtered to the TV. Keep DNS logs and payloads outside the collection. The R06 evidence supports keeping the working resolver behavior and investigating the legacy rule separately. Registry lookups associated the historical addresses with Microsoft-maintained cloud space. Service purpose and the source of rule hits remain unverified. No additional block is proposed.

The existing OpenWrt configuration was retained. OISD Big, Force DNS and DNS Guard are historical configuration labels. R06 verified the sampled resolver behavior and the presence of active redirect and reject rules. The exact loaded list and complete rule scope remain unverified.
