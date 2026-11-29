#!/usr/bin/env python3
"""Bounded security checks with reproducible, local evidence.

Source checks are evidence of implementation only. Live checks are evidence of
the specific endpoint at the recorded time. Neither proves a network-wide block.
"""

import argparse
import hashlib
import http.cookiejar
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = ROOT / "artifacts" / "security-evidence"


class CsrfInput(HTMLParser):
    def __init__(self):
        super().__init__()
        self.value = None

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if tag == "input" and fields.get("name") == "_csrf":
            self.value = fields.get("value")


class Audit:
    def __init__(self, args):
        self.args = args
        os.umask(0o077)
        self.run_dir = args.output / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        self.run_dir.mkdir(parents=True, exist_ok=False, mode=0o700)
        self.results = []
        self.started = datetime.now(timezone.utc).isoformat()

    def add(self, name, status, evidence, scope="source", detail=""):
        self.results.append(dict(name=name, status=status, scope=scope,
                                 evidence=evidence, detail=detail))

    def source(self, name, relative, patterns, detail):
        path = ROOT / relative
        if not path.is_file():
            self.add(name, "NOT_VERIFIED", {"file": relative}, detail=detail)
            return
        data = path.read_text(encoding="utf-8")
        found = [bool(re.search(pattern, data, re.MULTILINE)) for pattern in patterns]
        lines = sorted({data.count("\n", 0, re.search(p, data, re.MULTILINE).start()) + 1
                        for p, ok in zip(patterns, found) if ok})
        self.add(name, "SOURCE_PRESENT" if all(found) else "NOT_VERIFIED",
                 {"file": relative, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                  "matching_lines": lines, "patterns_found": found}, detail=detail)

    def static(self):
        self.source("website_csrf", "platform/MekoDataCTF_Website/middlewares/csrf.js",
                    [r"crypto\.randomBytes\(24\)", r"timingSafeEqual", r"x-csrf-token"],
                    "Source enforces per-session CSRF on state-changing requests.")
        self.source("website_login_throttle", "platform/MekoDataCTF_Website/controllers/authController.js",
                    [r"LOGIN_FAILURE_LIMIT", r"failedLogins\.take", r"failedLogins\.retry"],
                    "Application-level account throttle; live test needed to prove deployment.")
        self.source("website_early_limits", "platform/MekoDataCTF_Website/middlewares/traffic.js",
                    [r"LOGIN_IP_LIMIT", r"WEBSITE_IP_LIMIT", r"FLAG_INGRESS_PER_SECOND"],
                    "IP and submission ingress limits are configured in source.")
        self.source("website_security_headers", "platform/MekoDataCTF_Website/app.js",
                    [r"helmet\(", r"httpOnly: true", r"sameSite: 'lax'"],
                    "Header and cookie settings in application source.")
        self.source("website_submit_identity", "platform/MekoDataCTF_Website/routes/scoreboard.js",
                    [r"sessionTeam\(req\)", r"'X-Team-Token': session\.team\.token",
                     r"flags\.length > 100", r"redirect: 'error'"],
                    "Submit identity comes from the logged-in team; batch bound is 100.")
        self.source("forcad_receiver_token", "platform/ForcAD-demo/backend/services/http_receiver/views.py",
                    [r"X-Team-Token", r"get_team_id_by_token", r"len\(data\) > 100"],
                    "Receiver validates a team token before judging a bounded batch.")
        self.source("forcad_nginx_limits", "platform/ForcAD-demo/docker_config/nginx/http.conf.template",
                    [r"location /flags", r"client_max_body_size 10K", r"limit_req zone=token_limit",
                     r"limit_conn http_ip_conn"],
                    "Template has rate, connection and body limits; compare with deployed nginx.")
        self.source("lab_auth_throttle", "labs/full_rounds/app/security.py",
                    [r"MAX_FAILURES = 10", r"BLOCK_SECONDS = 900", r"def is_auth_limited"],
                    "Lab application has an in-process authentication throttle.")
        self.source("lab_fail2ban_provisioning", "labs/full_rounds/provisioning/trainee-access.yml",
                    [r"fail2ban", r"nftables-multiport"],
                    "Provisioning requests fail2ban; host check needed to show service is running.")
        self.source("lab_kernel_network_provisioning", "labs/full_rounds/provisioning/playbook.yml",
                    [r"net\.ipv4\.tcp_syncookies", r"net\.ipv4\.icmp_echo_ignore_all",
                     r"libapache2-mod-evasive"],
                    "VM playbook requests SYN cookies, ignored ICMP echo and Apache mod_evasive; deployment unverified.")
        self.source("lab_process_budget_provisioning", "labs/full_rounds/provisioning/playbook.yml",
                    [r"CPUQuota=", r"MemoryMax=", r"TasksMax="],
                    "Apache systemd resource budgets mitigate resource exhaustion; no fork bomb is executed.")
        self.source("crypto_service_budget_provisioning", "labs/full_rounds/provisioning/templates/meko-crypto.service.j2",
                    [r"CPUQuota=", r"MemoryMax=", r"TasksMax="],
                    "Crypto challenge service has systemd resource budgets in the template; runtime unit needs inspection.")
        self.source("pool_firewall_policy", "ops/pool_access.py",
                    [r"team_cidrs", r"management_cidrs", r"counter drop"],
                    "Policy renderer exists; host nftables check is required to prove deployment.")
        self.source("writeup_type_validation", "platform/MekoDataCTF_Website/services/writeupService.js",
                    [r"ALLOWED_EXT", r"detectKind\(signature", r"MAX_BYTES"],
                    "Archive extension, magic bytes and size are checked before malware scanning.")
        self.source("website_malware_scanner", "platform/MekoDataCTF_Website/services/malwareScanner.js",
                    [r"zINSTREAM", r"stream: OK", r"malwareDetected", r"scannerUnavailable"],
                    "Upload scan client rejects detections and scanner failures; clamd runtime still needs verification.")
        self.source("writeup_malware_gate", "platform/MekoDataCTF_Website/services/writeupService.js",
                    [r"await malwareScanner\.scan\(file\.path\)", r"fs\.renameSync"],
                    "Writeup is scanned before moving from staging into permanent storage.")
        self.source("incident_malware_gate", "platform/MekoDataCTF_Website/services/incidentService.js",
                    [r"await malwareScanner\.scan\(file\.data\)"],
                    "Incident evidence is scanned before any model writes.")
        self.add("malware_runtime_blocking", "NOT_VERIFIED",
                 {"file": "platform/MekoDataCTF_Website/clamav-compose.yml"},
                 detail="Source gates uploads, but clamd availability, signatures and live rejection require runtime checks.")
        for path in sorted((ROOT / "labs").glob("**/lab.json")):
            if "_template" in path.parts:
                continue
            relative = str(path.relative_to(ROOT))
            try:
                lab = json.loads(path.read_text(encoding="utf-8"))
                evidence = {"file": relative, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                            "tasks": lab.get("tasks", []), "service_ports": lab.get("service_ports", [])}
                self.add("challenge_inventory", "INVENTORIED", evidence,
                         detail="Declared challenge tasks; intentional vulnerabilities are competition content.")
            except (OSError, ValueError) as error:
                self.add("challenge_inventory", "ERROR", {"file": relative}, detail=str(error)[:200])

    @staticmethod
    def request(opener, url, method="GET", body=None, headers=None):
        req = urllib.request.Request(url, data=body, headers=headers or {}, method=method)
        try:
            with opener.open(req, timeout=8) as response:
                return response.status, dict(response.headers), response.read(128000).decode("utf-8", "replace")
        except urllib.error.HTTPError as error:
            return error.code, dict(error.headers), error.read(128000).decode("utf-8", "replace")

    def live(self):
        if self.args.website:
            base = self.args.website.rstrip("/")
            jar = http.cookiejar.CookieJar()
            opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
            try:
                status, headers, page = self.request(opener, base + "/login")
                parser = CsrfInput()
                parser.feed(page)
                cookies = [{"name": c.name, "secure": c.secure,
                            "httponly": any(k.lower() == "httponly" for k in c._rest),
                            "samesite": next((v for k, v in c._rest.items()
                                              if k.lower() == "samesite"), None)} for c in jar]
                session_cookie = next((c for c in cookies if c["name"] == "mekodata.sid"), None)
                cookie_ok = bool(session_cookie and session_cookie["httponly"] and
                                 str(session_cookie["samesite"]).lower() == "lax" and
                                 (not base.startswith("https://") or session_cookie["secure"]))
                header_ok = ("Content-Security-Policy" in headers and
                             headers.get("X-Content-Type-Options") == "nosniff")
                self.add("live_website_login_page", "PASS" if status == 200 and parser.value and
                         cookie_ok and header_ok else "FAIL",
                         {"url": base + "/login", "http_status": status,
                          "csrf_input_present": bool(parser.value), "cookies": cookies,
                          "cookie_ok": cookie_ok, "csp_present": "Content-Security-Policy" in headers,
                          "nosniff_present": headers.get("X-Content-Type-Options") == "nosniff"},
                         scope="live", detail="Checks the deployed response; does not record token or cookie values.")
                if parser.value:
                    payload = urllib.parse.urlencode({"email": "audit@example.invalid",
                                                      "password": "invalid", "_csrf": "invalid"}).encode()
                    bad, _, _ = self.request(opener, base + "/login", "POST", payload,
                                             {"Content-Type": "application/x-www-form-urlencoded"})
                    self.add("live_csrf_rejection", "PASS" if bad == 403 else "FAIL",
                             {"http_status": bad, "expected": 403}, scope="live",
                             detail="One invalid-CSRF login request; no credential guessing.")
                    if self.args.bruteforce:
                        email = "audit-" + uuid.uuid4().hex + "@example.invalid"
                        statuses = []
                        for _ in range(11):
                            payload = urllib.parse.urlencode({"email": email, "password": "invalid",
                                                              "_csrf": parser.value}).encode()
                            code, _, _ = self.request(opener, base + "/login", "POST", payload,
                                                      {"Content-Type": "application/x-www-form-urlencoded"})
                            statuses.append(code)
                            if code == 429:
                                break
                            time.sleep(0.1)
                        self.add("live_login_bruteforce_limit", "PASS" if 429 in statuses else "FAIL",
                                 {"statuses": statuses, "attempts": len(statuses), "expected_limit": 10},
                                 scope="live", detail="Bounded run against a unique nonexistent account; no password or email logged.")
            except (OSError, ValueError) as error:
                self.add("live_website", "ERROR", {"error_type": type(error).__name__},
                         scope="live", detail=str(error)[:200])
        if self.args.forcad:
            base = self.args.forcad.rstrip("/")
            try:
                status, _, _ = self.request(urllib.request.build_opener(), base + "/flags/",
                                            "PUT", b"[]", {"Content-Type": "application/json",
                                                           "X-Team-Token": "audit-invalid-" + uuid.uuid4().hex})
                self.add("live_forcad_invalid_token", "PASS" if status == 400 else "FAIL",
                         {"url": base + "/flags/", "http_status": status, "expected": 400},
                         scope="live", detail="One empty batch with a random invalid token; no scoring change.")
            except (OSError, ValueError) as error:
                self.add("live_forcad", "ERROR", {"error_type": type(error).__name__},
                         scope="live", detail=str(error)[:200])

    def network(self):
        if not self.args.network_target:
            return
        target = self.args.network_target
        ports = self.args.ports
        if shutil.which("ping"):
            p = subprocess.run(["ping", "-c", "1", "-W", "2", target],
                               capture_output=True, text=True, timeout=6)
            self.add("icmp_observation", "OBSERVED", {"host": target, "reachable": p.returncode == 0,
                     "exit_code": p.returncode}, scope="network",
                     detail="ICMP result alone does not prove a firewall rule.")
        else:
            self.add("icmp_observation", "SKIP", {"reason": "ping not installed"}, scope="network")
        if not shutil.which("nmap"):
            self.add("tcp_port_observation", "SKIP", {"reason": "nmap not installed"}, scope="network")
            return
        p = subprocess.run(["nmap", "-sT", "-Pn", "-n", "--max-retries", "1",
                            "--host-timeout", "20s", "-p", ports, target],
                           capture_output=True, text=True, timeout=30)
        observed = {int(port): state for port, state in re.findall(r"^(\d+)/tcp\s+(open|closed|filtered)",
                                                                   p.stdout, re.MULTILINE)}
        expected_closed = set(self.args.expect_closed)
        mismatches = {str(port): observed.get(port, "unknown") for port in expected_closed
                      if observed.get(port) not in ("closed", "filtered")}
        (self.run_dir / "nmap.txt").write_text(p.stdout + "\n" + p.stderr, encoding="utf-8")
        self.add("tcp_port_observation", "ERROR" if p.returncode != 0 else
                 "FAIL" if mismatches else "PASS" if expected_closed else "OBSERVED",
                 {"host": target, "ports": observed, "expected_closed": sorted(expected_closed),
                  "mismatches": mismatches, "exit_code": p.returncode, "raw_log": "nmap.txt"},
                 scope="network", detail="Only specified TCP ports on one explicit target were scanned.")

    def host_controls(self):
        checks = [
            ("listening_tcp", ["ss", "-lnt"]),
            ("nftables_rules", ["nft", "list", "ruleset"]),
            ("fail2ban_status", ["fail2ban-client", "status"]),
            ("fail2ban_sshd", ["fail2ban-client", "status", "sshd"]),
            ("apache_resource_limits", ["systemctl", "show", "apache2", "-p",
                                        "CPUQuotaPerSecUSec", "-p", "MemoryMax", "-p", "TasksMax"]),
            ("antivirus_presence", ["clamscan", "--version"]),
        ]
        for name, command in checks:
            if not shutil.which(command[0]):
                self.add(name, "NOT_VERIFIED", {"reason": command[0] + " not installed"},
                         scope="local_host")
                continue
            try:
                p = subprocess.run(command, capture_output=True, text=True, timeout=10)
                logfile = name + ".txt"
                (self.run_dir / logfile).write_text((p.stdout + "\n" + p.stderr)[-50000:], encoding="utf-8")
                self.add(name, "OBSERVED" if p.returncode == 0 else "NOT_VERIFIED",
                         {"command": command, "exit_code": p.returncode, "raw_log": logfile},
                         scope="local_host",
                         detail="Host observation only; presence of a process or scanner does not prove blocking.")
            except subprocess.TimeoutExpired:
                self.add(name, "ERROR", {"timeout_seconds": 10}, scope="local_host")
        for key, expected in (("net.ipv4.tcp_syncookies", "1"),
                              ("net.ipv4.icmp_echo_ignore_all", "1")):
            path = Path("/proc/sys") / key.replace(".", "/")
            try:
                value = path.read_text(encoding="ascii").strip()
                self.add("host_" + key.replace(".", "_"), "OBSERVED",
                         {"path": str(path), "value": value, "playbook_value": expected},
                         scope="local_host", detail="Value belongs to the machine running this audit, not necessarily a team VM.")
            except OSError:
                self.add("host_" + key.replace(".", "_"), "NOT_VERIFIED",
                         {"path": str(path)}, scope="local_host")

    def compose_controls(self):
        """Resolve Compose anchors without storing environment variables or secrets."""
        cwd = ROOT / "platform/ForcAD-demo"
        compose = cwd / "docker-compose.yml"
        if not shutil.which("docker"):
            self.add("compose_resource_config", "NOT_VERIFIED", {"reason": "docker CLI unavailable"}, scope="source")
            return
        try:
            proc = subprocess.run(["docker", "compose", "-f", str(compose), "config", "--format", "json"],
                                  cwd=cwd, capture_output=True, text=True, timeout=30)
            if proc.returncode:
                self.add("compose_resource_config", "ERROR",
                         {"exit_code": proc.returncode, "error_type": "compose config failed"}, scope="source")
                return
            services = json.loads(proc.stdout)["services"]
            safe = {}
            weak = []
            for name, config in sorted(services.items()):
                opts = config.get("security_opt") or []
                caps = config.get("cap_drop") or []
                row = {"cpus": config.get("cpus"), "mem_limit": config.get("mem_limit"),
                       "pids_limit": config.get("pids_limit"),
                       "no_new_privileges": any(str(x).lower().replace("=", ":") in
                                                ("no-new-privileges", "no-new-privileges:true") for x in opts),
                       "privileged": bool(config.get("privileged", False)),
                       "read_only": bool(config.get("read_only", False)),
                       "net_raw_dropped": "NET_RAW" in caps,
                       "log_max_size": (config.get("logging") or {}).get("options", {}).get("max-size"),
                       "log_max_file": (config.get("logging") or {}).get("options", {}).get("max-file")}
                safe[name] = row
                for field in ("cpus", "mem_limit", "pids_limit"):
                    if not row[field] or str(row[field]) in ("0", "-1"):
                        weak.append(name + ":" + field)
                if not row["no_new_privileges"] or row["privileged"]:
                    weak.append(name + ":privileges")
                if not row["log_max_size"] or not row["log_max_file"]:
                    weak.append(name + ":log_rotation")
            self.add("compose_resource_config", "SOURCE_PRESENT" if not weak else "FAIL",
                     {"file": str(compose.relative_to(ROOT)), "sha256": hashlib.sha256(compose.read_bytes()).hexdigest(),
                      "services": safe, "missing_or_weak": weak}, scope="source",
                     detail="Resolved configuration only. No malware or fork bomb executed; Docker runtime must be inspected separately.")
        except (OSError, ValueError, KeyError, subprocess.TimeoutExpired) as error:
            self.add("compose_resource_config", "ERROR", {"error_type": type(error).__name__}, scope="source")

    def runtime_controls(self):
        """Inspect only containers in this Compose project; never run a workload."""
        cwd = ROOT / "platform/ForcAD-demo"
        try:
            proc = subprocess.run(["docker", "compose", "-f", "docker-compose.yml", "ps", "-q"],
                                  cwd=cwd, capture_output=True, text=True, timeout=20)
            ids = [x for x in proc.stdout.splitlines() if re.fullmatch(r"[a-f0-9]{12,64}", x)]
            if proc.returncode or not ids:
                self.add("runtime_container_limits", "NOT_VERIFIED",
                         {"reason": "Docker daemon unavailable or project has no running containers",
                          "exit_code": proc.returncode}, scope="runtime")
                return
            inspect = subprocess.run(["docker", "inspect", *ids], capture_output=True, text=True, timeout=20)
            if inspect.returncode:
                self.add("runtime_container_limits", "NOT_VERIFIED",
                         {"reason": "docker inspect failed", "exit_code": inspect.returncode}, scope="runtime")
                return
            safe = {}
            weak = []
            observed_services = set()
            for container in json.loads(inspect.stdout):
                name = container.get("Name", "").lstrip("/")
                host = container.get("HostConfig") or {}
                service = (container.get("Config") or {}).get("Labels", {}).get("com.docker.compose.service", "")
                observed_services.add(service)
                row = {"id": container.get("Id", "")[:12], "running": bool((container.get("State") or {}).get("Running")),
                       "service": service,
                       "memory_bytes": host.get("Memory", 0), "pids_limit": host.get("PidsLimit", 0),
                       "cpu_quota": host.get("CpuQuota", 0), "nano_cpus": host.get("NanoCpus", 0),
                       "privileged": bool(host.get("Privileged")),
                       "no_new_privileges": any(str(x).startswith("no-new-privileges") for x in host.get("SecurityOpt") or [])}
                safe[name] = row
                if not (row["running"] and row["memory_bytes"] > 0 and row["pids_limit"] > 0 and
                        (row["cpu_quota"] > 0 or row["nano_cpus"] > 0) and
                        row["no_new_privileges"] and not row["privileged"]):
                    weak.append(name)
            required = {"admin-api", "bridge", "celery", "client-api", "events", "flower",
                        "http-receiver", "nginx", "postgres", "rabbitmq", "redis", "ticker"}
            missing = sorted(required - observed_services)
            self.add("runtime_container_limits", "PASS" if not weak and not missing else "FAIL",
                     {"containers": safe, "weak_containers": weak, "missing_services": missing}, scope="runtime",
                     detail="Docker-reported HostConfig of running project containers; no stress workload was run.")
        except (OSError, ValueError, subprocess.TimeoutExpired) as error:
            self.add("runtime_container_limits", "NOT_VERIFIED",
                     {"error_type": type(error).__name__}, scope="runtime")

    def dependency_audit(self):
        """Query registry advisories without changing the lockfile or packages."""
        cwd = ROOT / "platform/MekoDataCTF_Website"
        lockfile = cwd / "package-lock.json"
        if not shutil.which("npm") or not lockfile.is_file():
            self.add("website_dependency_advisories", "NOT_VERIFIED",
                     {"reason": "npm or package-lock.json unavailable"}, scope="dependencies")
            return
        try:
            proc = subprocess.run(["npm", "audit", "--omit=dev", "--json"], cwd=cwd,
                                  capture_output=True, text=True, timeout=60)
            data = json.loads(proc.stdout)
            if data.get("error") or "vulnerabilities" not in data:
                self.add("website_dependency_advisories", "NOT_VERIFIED",
                         {"error_code": (data.get("error") or {}).get("code"),
                          "exit_code": proc.returncode}, scope="dependencies")
                return
            advisories = []
            for name, item in sorted(data["vulnerabilities"].items()):
                references = []
                for via in item.get("via", []):
                    if isinstance(via, dict):
                        references.append({"title": via.get("title"), "url": via.get("url"),
                                           "affected_range": via.get("range")})
                advisories.append({"package": name, "severity": item.get("severity"),
                                   "installed_range": item.get("range"), "references": references})
            self.add("website_dependency_advisories", "OBSERVED",
                     {"file": str(lockfile.relative_to(ROOT)),
                      "sha256": hashlib.sha256(lockfile.read_bytes()).hexdigest(),
                      "counts": data.get("metadata", {}).get("vulnerabilities", {}),
                      "packages": advisories}, scope="dependencies",
                     detail="Registry advisory metadata for production dependencies. Presence alone does not prove an exploitable path.")
        except (OSError, ValueError, subprocess.TimeoutExpired) as error:
            self.add("website_dependency_advisories", "NOT_VERIFIED",
                     {"error_type": type(error).__name__}, scope="dependencies")

    def http_probes(self):
        """Inert, bounded probes; record status and latency without bodies or credentials."""
        events = []
        def send(url, method, body, headers):
            started = time.monotonic()
            try:
                code, response_headers, _ = self.request(urllib.request.build_opener(), url, method, body, headers)
                event = {"status": code, "elapsed_ms": round((time.monotonic() - started) * 1000, 2),
                         "retry_after": response_headers.get("Retry-After")}
            except (OSError, ValueError) as error:
                event = {"error_type": type(error).__name__,
                         "elapsed_ms": round((time.monotonic() - started) * 1000, 2)}
            events.append(event)
            return event.get("status")
        if self.args.website:
            base = self.args.website.rstrip("/")
            code = send(base + "/scoreboard/submit", "POST", b"[]", {"Content-Type": "application/json"})
            self.add("website_submit_requires_session", "PASS" if code == 401 else "FAIL" if code else "ERROR",
                     {"url": base + "/scoreboard/submit", "event": events[-1]}, scope="live",
                     detail="One unauthenticated empty submission; no flags or scoring changes.")
            code = send(base + "/login", "POST", b"a=" + b"x" * (205 * 1024),
                        {"Content-Type": "application/x-www-form-urlencoded"})
            self.add("website_oversize_form", "PASS" if code == 413 else "FAIL" if code else "ERROR",
                     {"url": base + "/login", "body_bytes": 2 + 205 * 1024, "event": events[-1]}, scope="live",
                     detail="One inert form above the configured 200 KiB parser limit; no account is created.")
        if self.args.forcad:
            base = self.args.forcad.rstrip("/")
            token = "audit-invalid-" + uuid.uuid4().hex
            for _ in range(4):
                send(base + "/flags/", "PUT", b"[]",
                     {"Content-Type": "application/json", "X-Team-Token": token})
            statuses = [event.get("status") for event in events[-4:]]
            self.add("forcad_token_rate_limit", "PASS" if 429 in statuses else
                     "ERROR" if None in statuses else "NOT_VERIFIED",
                     {"url": base + "/flags/", "events": events[-4:], "requests": 4}, scope="live",
                     detail="Four empty batches with the same random invalid token. 429 supports only this token and endpoint; missing 429 may reflect a direct backend URL.")
            code = send(base + "/flags/", "PUT", b" " * (11 * 1024),
                        {"Content-Type": "application/json", "X-Team-Token": "audit-invalid-" + uuid.uuid4().hex})
            self.add("forcad_body_limit", "PASS" if code == 413 else "FAIL" if code and code != 429 else "NOT_VERIFIED",
                     {"url": base + "/flags/", "body_bytes": 11 * 1024, "event": events[-1]}, scope="live",
                     detail="One invalid-token body above the 10 KiB Nginx limit. 429 is inconclusive due to rate limiting.")

    def challenge_tests(self):
        python = self.args.python
        suites = [
            ("website", ["node", "--test", "tests/traffic.test.js", "tests/submitTraffic.test.js",
                         "tests/httpsTraffic.test.js", "tests/incidents.test.js"],
             ROOT / "platform/MekoDataCTF_Website"),
            ("full_rounds", [python, "-m", "unittest", "discover", "-s", "tests", "-q"],
             ROOT / "labs/full_rounds"),
            ("mmoiws", [python, "-m", "unittest", "discover", "-s", "labs/mmoiws", "-p", "test_*.py", "-q"], ROOT),
            ("meko_boutique", [python, "-m", "pytest", "-q",
                               "labs/meko_boutique/tests/test_round_schedule.py"], ROOT),
        ]
        for name, command, cwd in suites:
            if not shutil.which(command[0]):
                self.add("challenge_suite_" + name, "NOT_VERIFIED", {"reason": command[0] + " not installed"},
                         scope="local_tests")
                continue
            try:
                p = subprocess.run(command, cwd=cwd, capture_output=True, text=True, timeout=240)
                output = (p.stdout + "\n" + p.stderr)[-50000:]
                (self.run_dir / (name + ".txt")).write_text(output, encoding="utf-8")
                blocked = p.returncode != 0 and ("ModuleNotFoundError: No module named" in output or
                                                 "No module named pytest" in output)
                status = "PASS" if p.returncode == 0 else "NOT_VERIFIED" if blocked else "FAIL"
                self.add("challenge_suite_" + name, status,
                         {"command": command, "exit_code": p.returncode, "raw_log": name + ".txt"},
                         scope="local_tests", detail="Local challenge tests; NOT_VERIFIED means missing dependencies. See raw log.")
            except subprocess.TimeoutExpired:
                self.add("challenge_suite_" + name, "ERROR", {"timeout_seconds": 240}, scope="local_tests")

    def save(self):
        report = {"started_utc": self.started, "finished_utc": datetime.now(timezone.utc).isoformat(),
                  "repo": str(ROOT), "hostname": socket.gethostname(), "results": self.results,
                  "meaning": {"SOURCE_PRESENT": "control found in source, deployment unverified",
                              "PASS": "observed expected result for this bounded check",
                              "NOT_VERIFIED": "no evidence of this control"}}
        raw = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        (self.run_dir / "results.json").write_text(raw, encoding="utf-8")
        lines = ["# Security evidence", "", f"Run: {self.started}", "",
                 "| Check | Status | Scope | Evidence |", "|---|---|---|---|"]
        for item in self.results:
            ev = item["evidence"]
            ref = ev.get("file") or ev.get("raw_log") or ev.get("url") or "results.json"
            lines.append(f"| {item['name']} | {item['status']} | {item['scope']} | {ref} |")
        lines += ["", "`SOURCE_PRESENT` proves code exists, not that the deployed host enforces it.",
                  "A passed port observation applies only to the recorded host, port and time.",
                  "Archive magic-byte checks do not prove malware prevention.",
                  "Exit code 0 means this bounded run had no FAIL/ERROR; it is not a security certification.", ""]
        (self.run_dir / "summary.md").write_text("\n".join(lines), encoding="utf-8")
        manifest = []
        for path in sorted(self.run_dir.iterdir()):
            if path.is_file() and path.name != "results.sha256":
                manifest.append(hashlib.sha256(path.read_bytes()).hexdigest() + "  " + path.name)
        (self.run_dir / "results.sha256").write_text("\n".join(manifest) + "\n", encoding="utf-8")
        print(self.run_dir)
        return 1 if any(x["status"] in ("FAIL", "ERROR") for x in self.results) else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--website", help="Website base URL for bounded live checks")
    parser.add_argument("--forcad", help="ForcAD base URL for invalid-token check")
    parser.add_argument("--bruteforce", action="store_true", help="Run at most 11 failed logins against a random nonexistent account")
    parser.add_argument("--network-target", help="One explicitly chosen host for ping and a narrow nmap TCP scan")
    parser.add_argument("--ports", default="22,80,443,3000,8080,18080", help="Comma-separated TCP ports, at most 32")
    parser.add_argument("--expect-closed", default="", help="Comma-separated ports expected closed or filtered")
    parser.add_argument("--challenge-tests", action="store_true", help="Run existing local website and challenge suites")
    parser.add_argument("--python", default=sys.executable, help="Python interpreter for challenge suites (for example, a prepared venv)")
    parser.add_argument("--host-controls", action="store_true", help="Record local listening sockets, nftables, fail2ban and AV presence")
    parser.add_argument("--compose-controls", action="store_true", help="Resolve Compose limits without storing secrets")
    parser.add_argument("--runtime-controls", action="store_true", help="Inspect running project containers without executing workloads")
    parser.add_argument("--http-probes", action="store_true", help="Run up to two inert Website and five ForcAD HTTP probes")
    parser.add_argument("--dependency-audit", action="store_true", help="Query npm production dependency advisories without changing packages")
    args = parser.parse_args()
    try:
        ports = [int(x) for x in args.ports.split(",")]
        args.expect_closed = [int(x) for x in args.expect_closed.split(",") if x]
        if not ports or len(ports) > 32 or any(x < 1 or x > 65535 for x in ports):
            raise ValueError("ports must contain 1-32 valid TCP ports")
        if any(x not in ports for x in args.expect_closed):
            raise ValueError("expected-closed ports must appear in --ports")
        if args.bruteforce and not args.website:
            raise ValueError("--bruteforce requires --website")
        if args.http_probes and not (args.website or args.forcad):
            raise ValueError("--http-probes requires --website or --forcad")
    except ValueError as error:
        parser.error(str(error))
    audit = Audit(args)
    audit.static()
    if args.compose_controls:
        audit.compose_controls()
    audit.live()
    if args.http_probes:
        audit.http_probes()
    audit.network()
    if args.host_controls:
        audit.host_controls()
    if args.runtime_controls:
        audit.runtime_controls()
    if args.dependency_audit:
        audit.dependency_audit()
    if args.challenge_tests:
        audit.challenge_tests()
    return audit.save()


if __name__ == "__main__":
    raise SystemExit(main())
