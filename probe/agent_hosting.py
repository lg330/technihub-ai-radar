"""rAIdar by TechniHub - where AI-agent tools are hosted (stdlib only, no key). Runs daily after probe/agents.py.
Takes the host names of remote MCP servers in the official registry (cache/mcp_hosts.json, written by agents.py),
resolves a sample to IPv4 addresses, and places each by country and network using DB-IP Lite
(CC BY 4.0, attribution "IP Geolocation by DB-IP", https://db-ip.com) via the ip-location-db packages on jsDelivr.
Servers on global edge networks (Cloudflare, Vercel, Fastly, Akamai, Netlify...) answer from many places,
so they are counted separately and not put on the map. Observe-only: one DNS lookup per host, no scanning.
Data file URLs to verify on the first live run. Writes site/data/agent_hosting.json."""
import bisect, csv, datetime as dt, io, ipaddress, json, re, socket, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA, CACHE = ROOT / "site" / "data", ROOT / "cache"
COUNTRY_CSV = "https://cdn.jsdelivr.net/npm/@ip-location-db/dbip-country/dbip-country-ipv4-num.csv"
ASN_CSV = "https://cdn.jsdelivr.net/npm/@ip-location-db/asn/asn-ipv4-num.csv"
UA = {"User-Agent": "TechniHub-AI-Radar/0.2 (+https://technihub.net)"}
MAX_HOSTS = 3000
EDGE = re.compile(r"cloudflare|vercel|fastly|akamai|netlify|edgio|bunny|cdn77|stackpath", re.I)

class RangeTable:
    """Sorted integer IP ranges -> value; built from 'start,end,value[,...]' rows."""
    def __init__(self, rows):
        rows = sorted(rows, key=lambda r: r[0])
        self.starts = [r[0] for r in rows]; self.rows = rows
    def get(self, ip_int):
        i = bisect.bisect_right(self.starts, ip_int) - 1
        if i >= 0 and self.rows[i][0] <= ip_int <= self.rows[i][1]: return self.rows[i][2]
        return None

def load_table(text, value_cols):
    rows = []
    for r in csv.reader(io.StringIO(text)):
        try: rows.append((int(r[0]), int(r[1]), tuple(r[c] for c in value_cols) if len(value_cols) > 1 else r[value_cols[0]]))
        except (ValueError, IndexError): continue
    return RangeTable(rows)

def resolve(host):
    try:
        for fam, _, _, _, addr in socket.getaddrinfo(host, 443, socket.AF_INET, socket.SOCK_STREAM):
            ip = ipaddress.ip_address(addr[0])
            if ip.is_global: return int(ip)
    except (OSError, UnicodeError):
        return None
    return None

def sample(hosts, n=MAX_HOSTS):
    hosts = sorted(set(hosts))
    if len(hosts) <= n: return hosts
    step = len(hosts) / n
    return [hosts[int(i * step)] for i in range(n)]

def summarise(ips, country, asn, centroids, now):
    by_cc, nets, edge, unknown = {}, {}, 0, 0
    for ip in ips:
        org = (asn.get(ip) or ("", ""))[1] if asn else ""
        if org: nets[org] = nets.get(org, 0) + 1
        if org and EDGE.search(org): edge += 1; continue
        cc = country.get(ip)
        if not cc or cc == "ZZ": unknown += 1; continue
        by_cc[cc] = by_cc.get(cc, 0) + 1
    placed = sum(by_cc.values())
    return {"generated_at": now.isoformat(), "resolved": len(ips), "placed": placed, "edge_networks": edge, "unknown": unknown,
            "by_country": [{"cc": cc, "n": n, "share": round(n / placed * 100, 1) if placed else 0, "ll": centroids.get(cc)}
                           for cc, n in sorted(by_cc.items(), key=lambda x: -x[1])],
            "top_networks": [{"org": o, "n": n} for o, n in sorted(nets.items(), key=lambda x: -x[1])[:12]],
            "label": "Where tools for AI agents are hosted: remote MCP servers from the official registry, placed by IP address (approximate)",
            "caveat": "Shows where the tools' servers are, not where agents or their users are. Servers on global edge networks are counted separately.",
            "credit": "IP Geolocation by DB-IP (db-ip.com), CC BY 4.0; ASN data via ip-location-db"}

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        return r.read().decode("utf-8", "replace")

def main():
    hosts_file = CACHE / "mcp_hosts.json"
    if not hosts_file.exists(): print("no host list yet; run probe/agents.py first"); return
    hosts = sample(json.loads(hosts_file.read_text()))
    socket.setdefaulttimeout(5)
    with ThreadPoolExecutor(32) as ex: ips = [ip for ip in ex.map(resolve, hosts) if ip]
    try: country = load_table(get(COUNTRY_CSV), [2])
    except Exception as e: print("country table failed:", type(e).__name__); return
    try: asn = load_table(get(ASN_CSV), [2, 3])
    except Exception as e: print("ASN table failed (networks skipped):", type(e).__name__); asn = None
    cent = {k: v for k, v in json.loads((ROOT / "probe" / "country_centroids.json").read_text()).items() if not k.startswith("_")}
    out = summarise(ips, country, asn, cent, dt.datetime.now(dt.timezone.utc).replace(microsecond=0))
    out["sampled_hosts"] = len(hosts)
    (DATA / "agent_hosting.json").write_text(json.dumps(out, indent=1))
    print(f"agent hosting: {out['resolved']} resolved, {out['placed']} placed, {out['edge_networks']} on edge networks")

if __name__ == "__main__":
    main()
