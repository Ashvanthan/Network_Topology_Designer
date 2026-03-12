import math
import ipaddress
class SubnetCalculator:

    def __init__(self, depts, base="192.168.0.0/16"):
        self.depts = depts
        self.base = ipaddress.IPv4Network(base, strict=False)
    def get_prefix(self, hosts):
        needed = hosts + 2
        bits = math.ceil(math.log2(needed)) if needed > 2 else 1
        return 32 - bits
    def get_info(self, net, name, hosts):
        all_hosts = list(net.hosts())
        usable = net.num_addresses - 2
        use_pct = (hosts / max(usable, 1)) * 100
        return {
            "department":     name,
            "network":        str(net.network_address),
            "prefix":         net.prefixlen,
            "subnet_mask":    str(net.netmask),
            "wildcard":       str(net.hostmask),
            "gateway":        str(all_hosts[0]) if all_hosts else "N/A",
            "first_host":     str(all_hosts[0]) if all_hosts else "N/A",
            "last_host":      str(all_hosts[-1]) if all_hosts else "N/A",
            "broadcast":      str(net.broadcast_address),
            "usable_hosts":   usable,
            "required_hosts": hosts,
            "utilisation":    f"{use_pct:.1f}%",
        }
    def calculate(self):
        sorted_depts = sorted(self.depts, key=lambda d: d["hosts"], reverse=True)

        results = []
        cur = self.base.network_address  
        for d in sorted_depts:
            prefix = self.get_prefix(d["hosts"])
            prefix = max(prefix, self.base.prefixlen)
            prefix = min(prefix, 30)
            block = 2 ** (32 - prefix)
            cur_int = int(cur)
            leftover = cur_int % block
            if leftover != 0:
                cur_int += block - leftover
            cur = ipaddress.IPv4Address(cur_int)
            subnet = ipaddress.IPv4Network(f"{cur}/{prefix}", strict=True)
            if not self.base.supernet_of(subnet):
                results.append({"department": d["name"], "error": "No space left"})
                continue
            results.append(self.get_info(subnet, d["name"], d["hosts"]))
            cur = ipaddress.IPv4Address(int(subnet.broadcast_address) + 1)
        used = sum(2 ** (32 - s["prefix"]) for s in results if "prefix" in s)
        total = self.base.num_addresses
        return {
            "base_network": str(self.base),
            "subnets": results,
            "summary": {
                "total_addresses": total,
                "used_addresses":  used,
                "free_addresses":  total - used,
            }
        }
class InfrastructurePlanner:
    ROUTER_PRICE    = 800
    SWITCH_PRICE    = 400
    FIREWALL_PRICE  = 1200
    AP_PRICE        = 250
    VPN_PRICE       = 1500
    UPS_PRICE       = 300
    PATCH_PRICE     = 80
    CABLE_PER_HOST  = 15
    def __init__(self, req):
        self.staff    = req.get("num_employees", 0)
        self.depts    = req.get("departments", [])
        self.floors   = req.get("num_floors", 1)
        self.budget   = req.get("budget_usd", 0)
        self.growth   = req.get("expected_growth", 20)
        self.redund   = req.get("redundancy", False)
        self.vpn      = req.get("vpn_required", False)
        self.wifi     = req.get("wireless", True)
        self.internet = req.get("internet_access", True)
    def routers(self):
        n = max(1, math.ceil(self.staff / 200))
        return n * 2 if self.redund else n
    def switches(self):
        n = math.ceil(self.staff / 40) + self.floors
        return n * 2 if self.redund else n
    def firewalls(self):
        if not self.internet:
            return 0
        return 2 if self.redund else 1
    def access_points(self):
        if not self.wifi:
            return 0
        return math.ceil(self.staff / 25) + self.floors - 1
    def vpn_gateways(self):
        if not self.vpn:
            return 0
        n = math.ceil(self.staff / 500)
        return n + 1 if self.redund else n
    def patch_panels(self):
        return math.ceil(self.staff / 24)
    def total_cost(self, r):
        c = 0
        c += r["routers"]       * self.ROUTER_PRICE
        c += r["switches"]      * self.SWITCH_PRICE
        c += r["firewalls"]     * self.FIREWALL_PRICE
        c += r["access_points"] * self.AP_PRICE
        c += r["vpn_gateways"]  * self.VPN_PRICE
        c += r["patch_panels"]  * self.PATCH_PRICE
        c += r["switches"]      * self.UPS_PRICE  
        c += self.staff         * self.CABLE_PER_HOST
        return round(c, 2)
    def calculate(self):
        r = {
            "routers":       self.routers(),
            "switches":      self.switches(),
            "firewalls":     self.firewalls(),
            "access_points": self.access_points(),
            "vpn_gateways":  self.vpn_gateways(),
            "vpn_tunnels":   len(self.depts) if self.vpn else 0,
            "patch_panels":  self.patch_panels(),
        }
        r["estimated_hardware_cost_usd"] = self.total_cost(r)
        r["budget_feasible"] = (
            r["estimated_hardware_cost_usd"] <= self.budget
            if self.budget > 0 else None
        )
        r["budget_gap"] = (
            round(r["estimated_hardware_cost_usd"] - self.budget, 2)
            if self.budget > 0 else None
        )
        r["growth_adjusted_cost_usd"] = round(
            r["estimated_hardware_cost_usd"] * (1 + self.growth / 100), 2
        )
        return r