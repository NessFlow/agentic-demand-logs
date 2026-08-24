#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Mesure de la demande agentique dans des journaux d'acces HTTP.

Ce script ne fabrique aucun chiffre. Il compte ce qu'il sait lire, declare ce
qu'il ne sait pas lire, et refuse de conclure quand le controle n'a pas pu
s'executer. Trois principes le gouvernent :

  1. Tout chiffre sort avec son denominateur et sa fenetre d'observation.
  2. Trois etats, jamais deux : `null` (non mesure) n'est pas `0` (mesure nul).
     Un controle d'identite qui n'a pas pu tourner rend `controle-indisponible`,
     jamais `usurpation presumee`.
  3. Aucune adresse IP ne sort d'ici, ni en clair, ni tronquee, ni hachee. Les
     adresses vivent en memoire le temps de la resolution inverse, et seul le
     verdict survit.

Dependances : bibliotheque standard de Python 3.9+ uniquement.

Usage
-----
  # 1. Rapatrier les referentiels d'adresses publies par les operateurs
  python3 analyze.py fetch-ranges

  # 2. Analyser un corpus (un ou plusieurs fichiers, .gz accepte)
  python3 analyze.py analyze --corpus A --description "SaaS en lancement" \
      --pays FR --secteur SaaS --stack "Laravel server-rendered" --cdn no \
      --pages-indexables 120 \
      --input /chemin/access.log --out out/A.json

  # 3. Assembler les tableaux comparatifs
  python3 analyze.py report --input out/A.json out/B.json out/C.json \
      --out docs/research/tables.md
"""

from __future__ import annotations

import argparse
import concurrent.futures
import gzip
import hashlib
import io
import ipaddress
import json
import os
import re
import socket
import sys
import time
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
RANGES_DIR = os.path.join(HERE, "ranges")
OPERATORS_PATH = os.path.join(HERE, "operators.json")

SCHEMA_VERSION = 1

# --------------------------------------------------------------------------
# Lecture des journaux
# --------------------------------------------------------------------------

# nginx/apache "combined", tolerant :
#   - un nom d'hote facultatif en tete (log_format avec $host)
#   - des champs supplementaires en queue ($request_time, $upstream_time...)
#   - l'identite et l'utilisateur distant, presents mais ignores
LINE_RE = re.compile(
    r"""^
    (?:(?P<vhost>[A-Za-z0-9\.\-\_\:]+)\s+)?          # $host optionnel
    (?P<ip>[0-9a-fA-F\.\:]+)                          # adresse client
    \s+\S+\s+\S+\s+                                   # ident, utilisateur
    \[(?P<ts>[^\]]+)\]\s+                             # horodatage
    "(?P<request>[^"]*)"\s+                           # requete
    (?P<status>\d{3})\s+                              # code
    (?P<bytes>\d+|-)                                  # octets
    (?:\s+"(?P<referer>[^"]*)"\s+"(?P<ua>[^"]*)")?    # referent, agent
    (?P<rest>.*)$
    """,
    re.VERBOSE,
)

TS_FORMATS = ("%d/%b/%Y:%H:%M:%S %z",)


def _open_any(path: str):
    """Ouvre un fichier, transparent au gzip, en tolerant les octets invalides.

    `errors="replace"` est un choix assume : un journal reel porte des octets
    qu'aucun encodage ne decode. Les jeter ferait disparaitre la ligne entiere,
    donc une requete reelle. On les remplace et on garde la ligne.
    """
    if path.endswith(".gz"):
        raw = gzip.open(path, "rb")
    else:
        raw = open(path, "rb")
    return io.TextIOWrapper(raw, encoding="utf-8", errors="replace", newline="")


def parse_ts(raw: str):
    for fmt in TS_FORMATS:
        try:
            return datetime.strptime(raw, fmt)
        except ValueError:
            continue
    return None


def parse_line(line: str):
    m = LINE_RE.match(line)
    if not m:
        return None
    ts = parse_ts(m.group("ts"))
    if ts is None:
        return None
    request = m.group("request") or ""
    parts = request.split(" ")
    if len(parts) >= 2:
        method, target = parts[0], parts[1]
    elif len(parts) == 1 and parts[0]:
        method, target = "-", parts[0]
    else:
        method, target = "-", "-"
    ua = m.group("ua") or ""
    referer = m.group("referer") or ""
    return {
        "ip": m.group("ip"),
        "ts": ts.astimezone(timezone.utc),
        "method": method,
        "target": target,
        "status": int(m.group("status")),
        "referer": "" if referer == "-" else referer,
        "ua": "" if ua == "-" else ua,
    }


def block_of(ip: str):
    """Bloc d'appartenance d'une adresse, /24 en v4 et /48 en v6.

    Ne sert QU'A compter : le bloc lui-meme ne sort jamais d'ici. Un operateur
    dont la verification est impossible reste jugeable sur un point : ses
    adresses sont-elles groupees, comme celles d'un parc unique, ou eparpillees,
    comme celles d'un botnet. Ce comptage repond sans nommer personne.
    """
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return None
    prefix = 24 if addr.version == 4 else 48
    return str(ipaddress.ip_network(f"{ip}/{prefix}", strict=False))


def make_redactor(tokens):
    """Retire d'une chaîne publiée tout jeton nommant le site mesuré.

    Les corpus sont décrits par leur FORME, jamais par leur nom. Or un nom de
    site se glisse dans des endroits qu'on n'inspecte pas : le nom du fichier de
    journal, et surtout les chaînes d'agent, qu'un scanner remplit parfois avec
    l'URL de sa cible (`http://<site>/wp-admin/install.php`). Ces chaînes sont
    un livrable, elles doivent sortir telles quelles, et telles quelles elles
    nommaient le site. Le caviardage est donc appliqué à l'ÉCRITURE du JSON,
    pas à l'affichage : ce qui n'est pas écrit ne peut pas fuir plus loin.
    """
    if not tokens:
        return lambda x: x
    ordered = sorted({t for t in tokens if t}, key=len, reverse=True)
    pattern = re.compile("|".join(re.escape(t) for t in ordered), re.IGNORECASE)
    return lambda x: pattern.sub("<site>", x) if isinstance(x, str) else x


def path_of(target: str) -> str:
    """Chemin nu, sans chaine de requete ni fragment, en minuscules.

    Un chemin absolu (proxy) est ramene a son chemin. Le rabattement en
    minuscules est un choix : `/LLMS.txt` et `/llms.txt` designent la meme
    demande cote agent, et les distinguer eparpillerait le comptage.
    """
    t = target.split("#", 1)[0].split("?", 1)[0]
    if t.startswith("http://") or t.startswith("https://"):
        slash = t.find("/", 8)
        t = t[slash:] if slash != -1 else "/"
    return t.lower() or "/"


# --------------------------------------------------------------------------
# Classification des agents
# --------------------------------------------------------------------------

BOT_MARKERS = ("bot", "crawler", "spider", "agent/", "fetcher", "scraper",
               "slurp", "archiver", "monitor", "preview", "probe")

BROWSER_MARKERS = ("mozilla/", "opera/", "chrome/", "safari/", "firefox/", "edg/")


class Classifier:
    def __init__(self, cfg: dict):
        self.agents = cfg["agents"]
        self.generic = tuple(s.lower() for s in cfg["generic_clients"])

    def classify(self, ua: str) -> dict:
        """Rend la classe d'un agent.

        L'ordre est une regle, pas une commodite : la liste positive passe
        AVANT toute heuristique. `meta-externalagent` s'annonce dans une chaine
        qui commence par `Mozilla/5.0 ... Chrome/145`, et une detection de
        navigateur posee en premier le rangerait parmi les humains.
        La liste est parcourue dans l'ordre du fichier, du plus specifique au
        plus general (`googlebot-image` avant `googlebot`).
        """
        low = ua.lower()
        for entry in self.agents:
            if entry["match"] in low:
                return {
                    "klass": entry["class"],
                    "label": entry["label"],
                    "operator": entry.get("operator"),
                    "known": True,
                }
        if not ua.strip():
            return {"klass": "non-classe", "label": "(agent absent)",
                    "operator": None, "known": False}
        if any(g in low for g in self.generic):
            return {"klass": "non-classe", "label": "(client generique)",
                    "operator": None, "known": False}
        if any(b in low for b in BOT_MARKERS):
            return {"klass": "non-classe", "label": "(robot non reconnu)",
                    "operator": None, "known": False}
        if any(b in low for b in BROWSER_MARKERS):
            return {"klass": "navigateur-presume", "label": "(navigateur)",
                    "operator": None, "known": False}
        return {"klass": "non-classe", "label": "(non identifiable)",
                "operator": None, "known": False}


# --------------------------------------------------------------------------
# Résolution DNS avec un délai qui existe vraiment
# --------------------------------------------------------------------------
#
# ⚠️ Pourquoi ce résolveur maison plutôt que `socket.gethostbyaddr`.
#
# Mesuré le 2026-08-23 sur le corpus B : le processus a cessé d'avancer pendant
# plus de quinze minutes, à 0,1 % de processeur, sans écrire une ligne ni lever
# une erreur. La cause : `socket.setdefaulttimeout()` ne s'applique PAS à
# `gethostbyaddr`, qui passe par le résolveur du système. L'option
# `--rdns-timeout` existait, était documentée, et ne faisait rien. Un délai qui
# ment est pire qu'un délai absent : il fait croire que le pire cas est borné.
#
# Ce client parle DNS sur UDP avec un vrai `settimeout()` sur la socket. Il
# distingue trois issues, et c'est cette distinction qui permet de ne jamais
# confondre « pas d'enregistrement PTR » (un FAIT : l'adresse n'est pas chez
# l'opérateur) et « le résolveur n'a pas répondu » (une panne : rien n'est
# prouvé, et le verdict doit être `contrôle indisponible`).

DNS_NO_ANSWER = object()   # personne n'a répondu : ce n'est pas un fait
QTYPE = {"A": 1, "AAAA": 28, "PTR": 12, "CNAME": 5}


def _system_nameservers():
    servers = []
    try:
        with open("/etc/resolv.conf", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                line = line.strip()
                if line.startswith("nameserver"):
                    parts = line.split()
                    if len(parts) >= 2:
                        servers.append(parts[1])
    except OSError:
        pass
    # Repli seulement si le système n'en déclare aucun. Ne jamais préférer un
    # résolveur public à celui de la machine : il ne voit pas les mêmes zones.
    return servers or ["1.1.1.1", "8.8.8.8"]


def _encode_name(name: str) -> bytes:
    out = bytearray()
    for label in name.rstrip(".").split("."):
        b = label.encode("idna") if any(ord(c) > 127 for c in label) else label.encode("ascii")
        if not 0 < len(b) < 64:
            raise ValueError("étiquette DNS hors bornes")
        out.append(len(b))
        out += b
    out.append(0)
    return bytes(out)


def _read_name(buf: bytes, off: int):
    """Lit un nom en suivant les pointeurs de compression.

    `seen` borne le suivi : un message forgé peut porter un pointeur qui boucle
    sur lui-même, et sans cette borne la lecture ne rendrait jamais la main.
    """
    labels = []
    seen = set()
    jumped = False
    end = off
    while True:
        if off >= len(buf):
            raise ValueError("nom tronqué")
        ln = buf[off]
        if ln & 0xC0 == 0xC0:
            if off + 1 >= len(buf):
                raise ValueError("pointeur tronqué")
            ptr = ((ln & 0x3F) << 8) | buf[off + 1]
            if not jumped:
                end = off + 2
                jumped = True
            if ptr in seen:
                raise ValueError("pointeur cyclique")
            seen.add(ptr)
            off = ptr
            continue
        if ln == 0:
            if not jumped:
                end = off + 1
            break
        off += 1
        labels.append(buf[off:off + ln].decode("ascii", "replace"))
        off += ln
    return ".".join(labels), end


def _parse_answers(data: bytes, qtype: str):
    qd = int.from_bytes(data[4:6], "big")
    an = int.from_bytes(data[6:8], "big")
    off = 12
    for _ in range(qd):
        _, off = _read_name(data, off)
        off += 4
    out = []
    for _ in range(an):
        _, off = _read_name(data, off)
        if off + 10 > len(data):
            break
        rtype = int.from_bytes(data[off:off + 2], "big")
        rdlen = int.from_bytes(data[off + 8:off + 10], "big")
        off += 10
        rstart = off
        off += rdlen
        if rtype == QTYPE["PTR"] and qtype == "PTR":
            name, _ = _read_name(data, rstart)
            out.append(name)
        elif rtype == QTYPE["A"] and qtype == "A" and rdlen == 4:
            out.append(str(ipaddress.IPv4Address(data[rstart:rstart + 4])))
        elif rtype == QTYPE["AAAA"] and qtype == "AAAA" and rdlen == 16:
            out.append(str(ipaddress.IPv6Address(data[rstart:rstart + 16])))
    return out


def dns_query(qname: str, qtype: str, servers, timeout: float, attempts: int = 2):
    """Interroge le DNS. Rend une liste de réponses, ou `DNS_NO_ANSWER`.

    Liste VIDE = un serveur a répondu et n'a rien : c'est un fait.
    `DNS_NO_ANSWER` = aucun serveur n'a répondu : ce n'en est pas un.
    """
    try:
        question = _encode_name(qname)
    except (ValueError, UnicodeError):
        return []
    tail = question + QTYPE[qtype].to_bytes(2, "big") + b"\x00\x01"

    for attempt in range(attempts):
        for server in servers:
            # Identifiant dérivé de la question : reproductible d'une exécution
            # à l'autre, contrairement à un tirage aléatoire, et distinct d'une
            # question à l'autre.
            ident = int.from_bytes(
                hashlib.sha256(f"{qname}|{qtype}|{attempt}".encode()).digest()[:2], "big")
            packet = (ident.to_bytes(2, "big")
                      + b"\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00" + tail)
            fam = socket.AF_INET6 if ":" in server else socket.AF_INET
            data = None
            try:
                sock = socket.socket(fam, socket.SOCK_DGRAM)
            except OSError:
                continue
            try:
                sock.settimeout(timeout)
                sock.sendto(packet, (server, 53))
                deadline_hits = 0
                while deadline_hits < 4:
                    buf, _ = sock.recvfrom(4096)
                    deadline_hits += 1
                    if len(buf) >= 12 and int.from_bytes(buf[:2], "big") == ident:
                        data = buf
                        break
            except (socket.timeout, TimeoutError, OSError):
                data = None
            finally:
                sock.close()

            if data is not None:
                try:
                    return _parse_answers(data, qtype)
                except ValueError:
                    return []
    return DNS_NO_ANSWER


# --------------------------------------------------------------------------
# Verification d'identite
# --------------------------------------------------------------------------

VERIFIED = "verifie"
SPOOFED = "usurpation-presumee"
UNVERIFIABLE = "non-verifiable"
UNAVAILABLE = "controle-indisponible"


class Verifier:
    """Statue sur l'identite revendiquee par un agent.

    Quatre sorties, dont trois seulement sont des etats de la mesure :

      verifie              -- l'adresse figure dans le referentiel publie par
                              l'operateur, ou la resolution inverse confirmee
                              par une resolution directe pointe chez lui.
      usurpation-presumee  -- l'operateur publie un moyen de verification, ce
                              moyen a pu s'executer, et il refuse l'adresse.
      non-verifiable       -- l'operateur ne publie aucun moyen.
      controle-indisponible -- l'operateur publie un moyen, mais il n'a pas pu
                              s'executer ici : referentiel absent du disque,
                              resolution inverse muette, verification desactivee.

    Le quatrieme n'est PAS un quatrieme etat de la realite : c'est l'aveu que la
    mesure n'a pas eu lieu. Il se publie a cote des trois autres, jamais fondu
    dedans. Le confondre avec `non-verifiable` ferait passer une panne de DNS
    pour une politique d'operateur ; le confondre avec `usurpation-presumee`
    accuserait un robot legitime.
    """

    def __init__(self, cfg: dict, ranges_dir: str, use_rdns: bool, rdns_timeout: float,
                 nameservers=None):
        self.rules = cfg["verification"]
        self.use_rdns = use_rdns
        self.rdns_timeout = rdns_timeout
        self.servers = nameservers or _system_nameservers()
        self._fwd_cache: dict[str, object] = {}
        self.nets: dict[str, list] = {}
        self.missing_range_files: set[str] = set()
        self.range_manifest = {}

        manifest_path = os.path.join(ranges_dir, "_fetched.json")
        if os.path.exists(manifest_path):
            with open(manifest_path, encoding="utf-8") as fh:
                self.range_manifest = json.load(fh)

        for op, rule in self.rules.items():
            nets = []
            for name in rule.get("range_files", []):
                p = os.path.join(ranges_dir, name + ".json")
                if not os.path.exists(p):
                    self.missing_range_files.add(name)
                    continue
                with open(p, encoding="utf-8") as fh:
                    doc = json.load(fh)
                for pref in doc.get("prefixes", []):
                    cidr = pref.get("ipv4Prefix") or pref.get("ipv6Prefix")
                    if not cidr:
                        continue
                    try:
                        nets.append(ipaddress.ip_network(cidr, strict=False))
                    except ValueError:
                        continue
            self.nets[op] = nets

        self._rdns_cache: dict[str, str | None] = {}

    def ranges_usable(self, operator: str) -> bool:
        rule = self.rules.get(operator, {})
        wanted = rule.get("range_files", [])
        if not wanted:
            return False
        return all(w not in self.missing_range_files for w in wanted) and bool(self.nets.get(operator))

    def in_ranges(self, operator: str, ip: str) -> bool:
        try:
            addr = ipaddress.ip_address(ip)
        except ValueError:
            return False
        return any(addr in net for net in self.nets.get(operator, []))

    def rdns_ok(self, operator: str, ip: str):
        """Résolution inverse confirmée par une résolution directe.

        Rend True/False quand le contrôle a pu s'exécuter, None quand il n'a
        pas pu. Une résolution inverse SEULE ne prouve rien : qui maîtrise une
        zone `in-addr.arpa` peut y écrire `crawl.googlebot.com`. C'est la
        résolution directe qui ferme la boucle, et elle est exigée.
        """
        suffixes = self.rules.get(operator, {}).get("rdns_suffixes", [])
        if not suffixes or not self.use_rdns:
            return None
        host = self._rdns(ip)
        if host is None:
            return None                      # personne n'a répondu
        host = host.rstrip(".").lower()
        if not any(host.endswith(sfx) for sfx in suffixes):
            return False                     # un fait : ce n'est pas chez eux
        addrs = self._forward(host, ip)
        if addrs is None:
            return None
        try:
            target = ipaddress.ip_address(ip)
        except ValueError:
            return False
        for a in addrs:
            try:
                if ipaddress.ip_address(a) == target:
                    return True
            except ValueError:
                continue
        return False

    def _rdns(self, ip: str):
        """Nom PTR, `""` s'il n'y en a pas, `None` si personne n'a répondu."""
        if ip in self._rdns_cache:
            return self._rdns_cache[ip]
        try:
            qname = ipaddress.ip_address(ip).reverse_pointer
        except ValueError:
            self._rdns_cache[ip] = ""
            return ""
        ans = dns_query(qname, "PTR", self.servers, self.rdns_timeout)
        if ans is DNS_NO_ANSWER:
            host = None
        elif not ans:
            # Le serveur a répondu et n'a aucun enregistrement. C'est un FAIT,
            # pas une panne : une adresse sans PTR ne peut pas appartenir à un
            # opérateur dont le seul moyen de vérification est le PTR.
            host = ""
        else:
            host = ans[0]
        self._rdns_cache[ip] = host
        return host

    def _forward(self, host: str, ip_hint: str):
        """Résolution directe, mémoïsée. `None` si personne n'a répondu."""
        if host in self._fwd_cache:
            cached = self._fwd_cache[host]
            return None if cached is DNS_NO_ANSWER else cached
        qtype = "AAAA" if ":" in ip_hint else "A"
        ans = dns_query(host, qtype, self.servers, self.rdns_timeout)
        self._fwd_cache[host] = ans
        return None if ans is DNS_NO_ANSWER else ans

    def verdict(self, operator: str | None, ip: str) -> str:
        if not operator:
            return UNVERIFIABLE
        rule = self.rules.get(operator)
        if rule is None or rule.get("means") == "none":
            return UNVERIFIABLE

        checked = False
        if self.ranges_usable(operator):
            checked = True
            if self.in_ranges(operator, ip):
                return VERIFIED

        r = self.rdns_ok(operator, ip)
        if r is True:
            return VERIFIED
        if r is False:
            checked = True

        return SPOOFED if checked else UNAVAILABLE


# --------------------------------------------------------------------------
# Referentiels d'adresses publies
# --------------------------------------------------------------------------

def cmd_fetch_ranges(args):
    cfg = json.load(open(OPERATORS_PATH, encoding="utf-8"))
    os.makedirs(args.out, exist_ok=True)
    manifest = {}
    failures = []

    for name, url in cfg["range_sources"].items():
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "agentic-demand-datanote/1.0"})
            with urllib.request.urlopen(req, timeout=args.timeout) as resp:
                body = resp.read()
                code = resp.status
        except Exception as exc:
            failures.append((name, url, f"transport: {exc}"))
            continue

        # Un code 200 ne prouve rien. Mesure du 2026-08-23 :
        # `search.developer.apple.com/nexistepas.json` repond 200 avec une page
        # HTML. Un rapatriement qui se fierait au code ecrirait du vide sur le
        # disque, et la verification d'identite deviendrait muette sans un mot.
        try:
            doc = json.loads(body.decode("utf-8"))
        except Exception:
            failures.append((name, url, f"charge non-JSON (code {code})"))
            continue
        if not isinstance(doc, dict) or not isinstance(doc.get("prefixes"), list) or not doc["prefixes"]:
            failures.append((name, url, f"JSON sans tableau `prefixes` non vide (code {code})"))
            continue

        dest = os.path.join(args.out, name + ".json")
        with open(dest, "wb") as fh:
            fh.write(body)
        manifest[name] = {
            "url": url,
            "http_status": code,
            "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "sha256": hashlib.sha256(body).hexdigest(),
            "prefix_count": len(doc["prefixes"]),
            "creation_time_declared": doc.get("creationTime"),
        }
        print(f"  ok   {name:<26} {len(doc['prefixes']):>5} prefixes")

    manifest_path = os.path.join(args.out, "_fetched.json")
    with open(manifest_path, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2, ensure_ascii=False, sort_keys=True)

    for name, url, why in failures:
        print(f"  ECHEC {name:<26} {why}", file=sys.stderr)
    print(f"\n{len(manifest)} referentiel(s) ecrit(s), {len(failures)} en echec.")
    if failures:
        print("Les operateurs concernes rendront `controle-indisponible`, jamais "
              "`non-verifiable` : l'absence est la notre, pas la leur.", file=sys.stderr)
    return 0


# --------------------------------------------------------------------------
# Contrôle : le journal porte-t-il l'adresse du client, ou celle du frontal ?
# --------------------------------------------------------------------------

def cmd_cdn_check(args):
    """Compare les adresses d'un journal aux plages publiées par un frontal.

    Question à laquelle ce contrôle répond, et à aucune autre : le serveur qui a
    écrit ce journal a-t-il enregistré l'adresse du CLIENT, ou celle du cache
    placé devant lui ? Si c'est la seconde, toute vérification d'identité fondée
    sur l'adresse est sans valeur, et il vaut mieux le savoir avant de publier
    un taux d'usurpation.

    Une part FAIBLE dit que le journal porte l'adresse réelle. Elle ne dit pas
    que le cache est absent, ni que les volumes sont complets : ce contrôle ne
    porte que sur l'adresse.
    """
    nets = []
    for path in args.ranges_file:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                try:
                    nets.append(ipaddress.ip_network(line, strict=False))
                except ValueError:
                    continue
    if not nets:
        print("ECHEC : aucune plage lue. Le contrôle n'a pas eu lieu ; il ne rend "
              "pas « pas de frontal », il ne rend rien.", file=sys.stderr)
        return 1

    seen: Counter = Counter()
    read = 0
    for path in args.input:
        with _open_any(path) as fh:
            for line in fh:
                if args.sample and read >= args.sample:
                    break
                rec = parse_line(line)
                if rec is None:
                    continue
                read += 1
                seen[rec["ip"]] += 1
        if args.sample and read >= args.sample:
            break

    inside = 0
    inside_requests = 0
    for ip, n in seen.items():
        try:
            addr = ipaddress.ip_address(ip)
        except ValueError:
            continue
        if any(addr in net for net in nets):
            inside += 1
            inside_requests += n

    out = {
        "corpus": args.corpus,
        "ranges_files": [os.path.basename(x) for x in args.ranges_file],
        "prefixes_loaded": len(nets),
        "requests_examined": read,
        "sample_limit": args.sample,
        "distinct_addresses": len(seen),
        "addresses_in_frontal_ranges": inside,
        "share_addresses": round(inside / len(seen), 6) if seen else None,
        # C'est CETTE part qui tranche. Un serveur qui journalise l'adresse de
        # son frontal au lieu de celle du client la porte à ~1.0 : quelques
        # adresses y émettent la totalité du trafic. Une part d'ADRESSES non
        # nulle, elle, s'explique sans anomalie : des visiteurs et des robots
        # sortent légitimement du réseau d'un CDN (tunnels, agents hébergés).
        "requests_in_frontal_ranges": inside_requests,
        "share_requests": round(inside_requests / read, 6) if read else None,
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))
    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        prev = {}
        if os.path.exists(args.out):
            with open(args.out, encoding="utf-8") as fh:
                prev = json.load(fh)
        prev[args.corpus] = out
        with open(args.out, "w", encoding="utf-8") as fh:
            json.dump(prev, fh, ensure_ascii=False, indent=2, sort_keys=True)
    return 0


# --------------------------------------------------------------------------
# Analyse d'un corpus
# --------------------------------------------------------------------------

def cmd_analyze(args):
    cfg = json.load(open(OPERATORS_PATH, encoding="utf-8"))
    classifier = Classifier(cfg)
    verifier = Verifier(cfg, args.ranges, use_rdns=not args.no_rdns, rdns_timeout=args.rdns_timeout)

    redact = make_redactor(args.redact)
    self_ua = (args.self_ua or "").lower() or None
    known_paths = set(cfg["agentic_paths"])
    scanner_sigs = tuple(cfg["scanner_signatures"])
    ai_referers = cfg["ai_referers"]

    win_from = datetime.fromisoformat(args.window_from).replace(tzinfo=timezone.utc) if args.window_from else None
    win_to = datetime.fromisoformat(args.window_to).replace(tzinfo=timezone.utc) if args.window_to else None

    stats = {
        "lines_read": 0,
        "lines_unparsed": 0,
        "lines_out_of_window": 0,
        "requests": 0,
        "unclassified_ua_dropped_requests": 0,
        # Une requête sans aucune chaîne d'agent n'a pas de ligne dans le
        # tableau 2 ter, mais elle est bien comptée dans sa classe. Sans ce
        # compteur, l'écart entre les deux passerait pour une longue traîne de
        # chaînes rares alors que c'est une absence de chaîne.
        "requests_without_user_agent": 0,
        # ⚠️ Trafic émis par l'outillage de CELUI QUI MESURE. Mesuré le
        # 2026-08-23 : le robot d'audit de l'observateur pesait 46 688 requêtes
        # sur un des corpus, et il n'était visible que parce que sa chaîne
        # d'agent portait un nom de domaine qui a déclenché le contrôle de
        # fuite. Le caviarder l'aurait rendu invisible tout en le laissant dans
        # les totaux : la pire des deux options. Il est donc compté à part,
        # publié, et laissé dans les totaux, qui le disent.
        "requests_from_observer_tooling": 0,
    }
    unparsed_samples = []

    first_ts = last_ts = None
    per_class = Counter()
    per_class_status = defaultdict(Counter)
    per_agent = Counter()
    per_agent_status = defaultdict(Counter)
    agent_operator = {}
    agent_class = {}

    # chemins agentiques : cle = (path)
    path_req = Counter()
    path_uas = defaultdict(set)
    path_status = defaultdict(Counter)
    path_first = {}
    path_last = {}
    path_class = defaultdict(Counter)
    path_scanner_suspect = Counter()
    # Jours DISTINCTS où un chemin a été demandé. C'est ce qui rend la demande
    # d'un chemin rare comparable entre deux corpus de durées inégales : une
    # fenêtre de quatorze jours a mécaniquement plus d'occasions de voir passer
    # une requête unique qu'une fenêtre de deux jours, et un volume par jour ne
    # corrige pas ça. Une part de JOURS, si.
    path_days = defaultdict(set)
    corpus_days: set[str] = set()

    wellknown_seen = Counter()

    # identite : cle = (agent_label, ip) -> on ne resout chaque ip qu'une fois
    identity_pairs = defaultdict(Counter)   # label -> Counter(ip) : compte de requetes
    ip_claims = defaultdict(set)            # ip -> {label revendique}

    # referents IA
    ref_visits = Counter()
    ref_landing = defaultdict(Counter)
    ref_by_day = defaultdict(Counter)
    ref_from_bots = Counter()

    unclassified_ua = Counter()
    dropped_ua_distinct: set[str] = set()
    # Chemins distincts servis en 2xx a un moteur de recherche classique.
    # Ce n'est PAS le nombre de pages indexables du site : c'est ce qu'un moteur
    # a effectivement obtenu sur la fenetre. Sur un catalogue profond ou un site
    # d'actualite, un sitemap ne dit rien d'utile (62 URL declarees pour des
    # dizaines de milliers d'articles) ; cette mesure, elle, vient du journal.
    classic_2xx_paths: set[str] = set()
    classic_2xx_capped = 0
    scanner_hits = Counter()

    for path in args.input:
        with _open_any(path) as fh:
            for line in fh:
                if not line.strip():
                    continue
                stats["lines_read"] += 1
                rec = parse_line(line)
                if rec is None:
                    stats["lines_unparsed"] += 1
                    if len(unparsed_samples) < 5:
                        unparsed_samples.append(line[:200].rstrip())
                    continue
                ts = rec["ts"]
                if win_from and ts < win_from:
                    stats["lines_out_of_window"] += 1
                    continue
                if win_to and ts >= win_to:
                    stats["lines_out_of_window"] += 1
                    continue

                stats["requests"] += 1
                day = ts.date().isoformat()
                corpus_days.add(day)
                if first_ts is None or ts < first_ts:
                    first_ts = ts
                if last_ts is None or ts > last_ts:
                    last_ts = ts

                if not rec["ua"].strip():
                    stats["requests_without_user_agent"] += 1
                if self_ua and self_ua in rec["ua"].lower():
                    stats["requests_from_observer_tooling"] += 1
                cl = classifier.classify(rec["ua"])
                klass, label, operator = cl["klass"], cl["label"], cl["operator"]
                per_class[klass] += 1
                per_class_status[klass][rec["status"] // 100] += 1
                if cl["known"]:
                    per_agent[label] += 1
                    per_agent_status[label][rec["status"] // 100] += 1
                    agent_operator[label] = operator
                    agent_class[label] = klass
                    identity_pairs[label][rec["ip"]] += 1
                    ip_claims[rec["ip"]].add(label)
                else:
                    if klass == "non-classe" and rec["ua"]:
                        key = redact(rec["ua"])[:220]
                        if key in unclassified_ua or len(unclassified_ua) < args.max_distinct_ua:
                            unclassified_ua[key] += 1
                        else:
                            # Plafond memoire. Il n'est PAS silencieux : les deux
                            # compteurs ci-dessous partent dans la sortie, et le
                            # rapport les affiche. Une coupe qu'on ne voit pas se
                            # lit comme une couverture complete.
                            dropped_ua_distinct.add(key)
                            stats["unclassified_ua_dropped_requests"] += 1

                p = path_of(rec["target"])

                if klass == "classique" and 200 <= rec["status"] < 300:
                    if len(classic_2xx_paths) < args.max_distinct_paths:
                        classic_2xx_paths.add(p)
                    elif p not in classic_2xx_paths:
                        classic_2xx_capped += 1

                if p.startswith("/.well-known/"):
                    wellknown_seen[p] += 1

                if p in known_paths or p.startswith("/.well-known/"):
                    path_req[p] += 1
                    path_uas[p].add(redact(rec["ua"])[:220])
                    path_status[p][rec["status"]] += 1
                    path_class[p][klass] += 1
                    path_days[p].add(day)
                    if p not in path_first or ts < path_first[p]:
                        path_first[p] = ts
                    if p not in path_last or ts > path_last[p]:
                        path_last[p] = ts

                if any(sig in p for sig in scanner_sigs):
                    scanner_hits[p] += 1
                    if cl["known"]:
                        path_scanner_suspect[label] += 1

                if rec["referer"]:
                    host = rec["referer"].split("//", 1)[-1].split("/", 1)[0].split(":", 1)[0].lower()
                    brand = ai_referers.get(host)
                    if brand:
                        if klass == "navigateur-presume":
                            ref_visits[brand] += 1
                            ref_landing[brand][p] += 1
                            ref_by_day[brand][ts.date().isoformat()] += 1
                        else:
                            ref_from_bots[brand] += 1

    # ---- verification d'identite : une resolution par adresse, jamais plus ----
    verdicts = defaultdict(Counter)          # label -> Counter(etat) en REQUETES
    verdicts_ip = defaultdict(Counter)       # label -> Counter(etat) en ADRESSES
    ip_verdict_cache: dict[tuple, str] = {}

    # Ordre TOTAL et explicite : la plus bavarde d'abord, puis l'etiquette, puis
    # l'adresse. Sans cet ordre, un plafond couperait un echantillon different a
    # chaque execution et deux passages sur le meme journal ne se compareraient
    # plus.
    all_pairs = sorted(
        ((label, ip) for label, ips in identity_pairs.items() for ip in ips),
        key=lambda pr: (-identity_pairs[pr[0]][pr[1]], pr[0], pr[1]),
    )
    rdns_capped = 0
    if args.rdns_max and len(all_pairs) > args.rdns_max:
        rdns_capped = len(all_pairs) - args.rdns_max
        capped_pairs = all_pairs[args.rdns_max:]
        all_pairs = all_pairs[:args.rdns_max]
        for pair in capped_pairs:
            # Le plafond n'accuse personne et n'innocente personne : il declare
            # que le controle n'a pas eu lieu.
            ip_verdict_cache[pair] = UNAVAILABLE

    if all_pairs and not args.no_rdns:
        # La resolution inverse est le seul appel reseau de l'analyse. On la
        # parallelise, sans quoi un corpus a plusieurs milliers d'adresses
        # distinctes prendrait des heures.
        def resolve(pair):
            label, ip = pair
            return pair, verifier.verdict(agent_operator.get(label), ip)

        with concurrent.futures.ThreadPoolExecutor(max_workers=args.rdns_workers) as pool:
            for pair, v in pool.map(resolve, all_pairs):
                ip_verdict_cache[pair] = v
    else:
        for label, ip in all_pairs:
            ip_verdict_cache[(label, ip)] = verifier.verdict(agent_operator.get(label), ip)

    for label, ips in identity_pairs.items():
        for ip, n in ips.items():
            v = ip_verdict_cache[(label, ip)]
            verdicts[label][v] += n
            verdicts_ip[label][v] += 1

    span_days = None
    if first_ts and last_ts:
        span = (last_ts - first_ts).total_seconds() / 86400.0
        span_days = round(span, 4) if span > 0 else None

    out = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "corpus": {
            "id": args.corpus,
            "description": args.description,
            "pays": args.pays,
            "secteur": args.secteur,
            "stack": args.stack,
            "cdn": args.cdn,
            "pages_indexables_ordre": args.pages_indexables,
            "distinct_2xx_paths_classic_crawlers": len(classic_2xx_paths),
            "distinct_2xx_paths_capped": classic_2xx_capped,
            "distinct_2xx_paths_cap": args.max_distinct_paths,
            "log_format": args.log_format,
            # Le NOM d'un fichier de journal nomme souvent le site. Seul le
            # nombre de fichiers sort d'ici ; qui rejoue la mesure connaît ses
            # propres chemins.
            "source_count": len(args.input),
            "source_label": args.source_label,
        },
        "window": {
            "requested_from": args.window_from,
            "requested_to": args.window_to,
            "observed_first": first_ts.isoformat() if first_ts else None,
            "observed_last": last_ts.isoformat() if last_ts else None,
            "observed_days": span_days,
            "calendar_days_with_traffic": len(corpus_days),
        },
        "parsing": {
            **stats,
            "unparsed_share": (round(stats["lines_unparsed"] / stats["lines_read"], 6)
                               if stats["lines_read"] else None),
            "unparsed_samples": unparsed_samples,
            "unclassified_ua_cap": args.max_distinct_ua,
            "unclassified_ua_kept_distinct": len(unclassified_ua),
            "unclassified_ua_dropped_distinct": len(dropped_ua_distinct),
        },
        "verification_setup": {
            "rdns_enabled": not args.no_rdns,
            "rdns_cap": args.rdns_max,
            "rdns_addresses_capped": rdns_capped,
            "rdns_addresses_resolved": len(all_pairs),
            "missing_range_files": sorted(verifier.missing_range_files),
            "range_manifest": verifier.range_manifest,
        },
        "classes": {
            "requests": dict(per_class),
            "status_families": {k: dict(v) for k, v in per_class_status.items()},
        },
        "agents": {
            label: {
                "class": agent_class[label],
                "operator": agent_operator.get(label),
                "requests": per_agent[label],
                "distinct_ips": len(identity_pairs[label]),
                "status_families": dict(per_agent_status[label]),
                "identity_requests": dict(verdicts[label]),
                "identity_addresses": dict(verdicts_ip[label]),
                "requests_on_scanner_signature_paths": path_scanner_suspect.get(label, 0),
                "distinct_address_blocks": len({b for b in
                                                (block_of(ip) for ip in identity_pairs[label])
                                                if b}),
                "busiest_address_share_of_spoofed": _busiest_share(
                    identity_pairs[label], ip_verdict_cache, label, SPOOFED),
            }
            for label in sorted(per_agent)
        },
        "identity_cycling": _identity_cycling(ip_claims, agent_operator),
        "agentic_paths": {
            p: {
                "requests": path_req[p],
                "distinct_uas": len(path_uas[p]),
                "uas_sample": sorted(path_uas[p])[:6],
                "status_codes": dict(sorted(path_status[p].items())),
                "by_class": dict(path_class[p]),
                "days_seen": len(path_days[p]),
                "first": path_first[p].isoformat(),
                "last": path_last[p].isoformat(),
                "in_reference_list": p in known_paths,
            }
            for p in sorted(path_req)
        },
        "agentic_paths_never_requested": sorted(known_paths - set(path_req)),
        "wellknown_discovered": dict(wellknown_seen.most_common()),
        "ai_referers": {
            "visits": dict(ref_visits),
            "landing_pages": {b: dict(c.most_common(15)) for b, c in ref_landing.items()},
            "by_day": {b: dict(sorted(c.items())) for b, c in ref_by_day.items()},
            "same_referer_on_non_browser_ua": dict(ref_from_bots),
        },
        "scanner_signature_paths": dict(scanner_hits.most_common(40)),
        "unclassified_user_agents": dict(unclassified_ua.most_common(args.top_unclassified)),
    }

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, ensure_ascii=False)

    print(f"corpus {args.corpus} : {stats['requests']} requetes retenues, "
          f"{stats['lines_unparsed']} ligne(s) illisible(s), "
          f"fenetre {out['window']['observed_first']} -> {out['window']['observed_last']}")
    if verifier.missing_range_files:
        print("  referentiels absents : " + ", ".join(sorted(verifier.missing_range_files)))
    print(f"  ecrit dans {args.out}")
    return 0


def _busiest_share(ips: Counter, cache: dict, label: str, state: str):
    """Part des requetes d'un etat portee par l'adresse la plus bavarde.

    Un taux d'usurpation de 100 % ne dit pas la meme chose selon qu'il vient
    d'une machine unique ou de quarante. Rend `None` quand l'etat n'a ete
    prononce sur aucune requete : un denominateur nul ne donne pas zero.
    """
    tot = 0
    per_ip = Counter()
    for ip, n in ips.items():
        if cache.get((label, ip)) == state:
            tot += n
            per_ip[ip] += n
    if tot == 0:
        return None
    return {"requests": tot, "addresses": len(per_ip),
            "busiest_share": round(per_ip.most_common(1)[0][1] / tot, 4)}


def _identity_cycling(ip_claims: dict, agent_operator: dict):
    """Adresses ayant revendique plusieurs operateurs DISTINCTS.

    Une meme adresse qui s'annonce tour a tour Googlebot puis ClaudeBot ne peut
    pas etre les deux. Le comptage se fait sur l'OPERATEUR, pas sur l'etiquette :
    `Googlebot` et `Googlebot-Image` sont le meme emetteur, et les compter comme
    deux identites fabriquerait un signal la ou il n'y a rien.
    Aucune adresse ne sort d'ici : seulement des combinaisons et des comptes.
    """
    combos = Counter()
    n_multi = 0
    for ip, labels in ip_claims.items():
        ops = {agent_operator.get(l) for l in labels}
        ops.discard(None)
        if len(ops) >= 2:
            n_multi += 1
            combos[" + ".join(sorted(labels))] += 1
    return {
        "addresses_claiming_two_or_more_operators": n_multi,
        "addresses_with_any_claim": len(ip_claims),
        "combinations": dict(combos.most_common(20)),
    }


# --------------------------------------------------------------------------
# Contrôle de la note produite
# --------------------------------------------------------------------------

IPV4_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
IPV6_RE = re.compile(r"\b(?:[0-9a-fA-F]{1,4}:){2,7}[0-9a-fA-F]{1,4}\b")


def _code_spans(line: str):
    """Intervalles couverts par des `...` sur une ligne."""
    spans = []
    start = None
    for i, ch in enumerate(line):
        if ch == "`":
            if start is None:
                start = i
            else:
                spans.append((start, i))
                start = None
    return spans


def cmd_check_note(args):
    """Refuse une note qui publierait une adresse ou un nom interdit.

    Sur les adresses, le contrôle ne peut pas être « aucun motif d'adresse » :
    une chaîne d'agent contient des numéros de version qui en ont exactement la
    forme (`Chrome/145.0.0.0`), et ces chaînes sont un livrable. Le contrôle
    porte donc sur l'ENDROIT : tout motif d'adresse doit se trouver à
    l'intérieur d'un fragment de code, c'est-à-dire dans une valeur recopiée
    d'un journal, jamais dans une phrase ni dans une cellule que le script
    aurait calculée. Le script ne calcule aucune adresse ; s'il en sortait une,
    elle atterrirait hors fragment et ce contrôle la verrait.
    """
    text = open(args.input, encoding="utf-8").read()
    outside = []
    inside = set()
    for lineno, line in enumerate(text.split("\n"), 1):
        spans = _code_spans(line)
        for rx in (IPV4_RE, IPV6_RE):
            for m in rx.finditer(line):
                a, b = m.span()
                if any(lo < a and b <= hi for lo, hi in spans):
                    inside.add(m.group(0))
                else:
                    outside.append((lineno, m.group(0), line.strip()[:120]))

    forbidden = []
    low = text.lower()
    for token in args.forbid:
        n = low.count(token.lower())
        if n:
            forbidden.append((token, n))

    print(f"  motifs d'adresse dans un fragment de code : {len(inside)} distinct(s) "
          f"(numéros de version des chaînes d'agent)")
    for tok in sorted(inside)[:12]:
        print(f"      {tok}")
    print(f"  motifs d'adresse HORS fragment de code    : {len(outside)}")
    for lineno, tok, ctx in outside[:10]:
        print(f"      ligne {lineno} : {tok}   |   {ctx}")
    print(f"  jetons interdits trouvés                  : {len(forbidden)}")
    for tok, n in forbidden:
        print(f"      {tok} x{n}")

    if outside or forbidden:
        print("\nNOTE REFUSÉE.", file=sys.stderr)
        return 1
    print("\nNote conforme : aucune adresse hors fragment, aucun jeton interdit.")
    return 0


# --------------------------------------------------------------------------
# Assemblage des tableaux
# --------------------------------------------------------------------------

CLASS_LABELS = {
    "training": "Training",
    "search-index": "Search-index",
    "user-triggered": "User-triggered",
    "classique": "Classique",
    "non-classe": "Non classé",
    "navigateur-presume": "Navigateur présumé",
}

STATE_LABELS = {
    VERIFIED: "vérifié",
    SPOOFED: "usurpation présumée",
    UNVERIFIABLE: "non vérifiable",
    UNAVAILABLE: "contrôle indisponible",
}

NM = "non mesuré"


def fmt_int(n):
    return NM if n is None else f"{n:,}".replace(",", " ")


def per_day(n, days):
    """Valeur par jour. Rend None si la fenetre est inconnue ou nulle.

    Un denominateur absent ne donne pas zero : il ne donne rien.
    """
    if n is None or not days:
        return None
    return n / days


def fmt_rate(n, days, digits=None):
    """Valeur par jour. Précision adaptée à l'ordre de grandeur.

    Deux décimales sur 2 403 227,19 sont du bruit ; sur 0,07 elles sont
    l'information. Rien n'est arrondi vers le haut : `0.07` reste `0.07`.
    """
    v = per_day(n, days)
    if v is None:
        return NM
    if digits is None:
        digits = 2 if v < 100 else (1 if v < 10000 else 0)
    return f"{v:,.{digits}f}".replace(",", " ")


def share(n, d):
    """Part avec son denominateur, ou rien. Jamais un pourcentage nu."""
    if d in (None, 0):
        return NM
    return f"{100.0 * n / d:.1f} % ({fmt_int(n)}/{fmt_int(d)})"


ACME_RE = re.compile(r"^(/\.well-known/acme-challenge)/[A-Za-z0-9_\-]{20,}$")


def collapse_acme(path: str):
    """Regroupe les jetons de validation de certificat sous un seul libelle.

    Une emission de certificat cree un chemin unique et jetable. Les laisser
    un par un remplit le tableau de centaines de lignes a trois requetes et
    enterre le signal que la mesure cherche. Le regroupement est un choix
    d'AFFICHAGE : le detail reste dans le JSON, et il ne s'applique qu'aux
    jetons (20 caracteres et plus, sans point). `acme-challenge/admin.php` et
    `acme-challenge/index.php` ne sont pas des jetons : ce sont des sondes, et
    elles gardent leur ligne.
    """
    m = ACME_RE.match(path)
    return (m.group(1) + "/<jeton>") if m else path


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join("---" for _ in headers) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(c) for c in r) + " |")
    return "\n".join(out)


def window_note(docs):
    firsts = [d["window"]["observed_first"] for d in docs]
    lasts = [d["window"]["observed_last"] for d in docs]
    days = [d["window"]["observed_days"] for d in docs]
    identical = len(set(firsts)) == 1 and len(set(lasts)) == 1
    parts = []
    for d in docs:
        w = d["window"]
        parts.append(f"{d['corpus']['id']} : {w['observed_first']} -> {w['observed_last']} "
                     f"({w['observed_days']} j)")
    head = ("Fenêtres d'observation IDENTIQUES." if identical
            else "⚠️ Fenêtres d'observation DIFFÉRENTES : tout volume brut est incomparable "
                 "entre corpus. Les colonnes `/j` normalisent, les colonnes brutes ne le font pas.")
    return head + "  \n" + "  \n".join(parts), identical, days


def cmd_report(args):
    docs = []
    for p in args.input:
        with open(p, encoding="utf-8") as fh:
            docs.append(json.load(fh))
    docs.sort(key=lambda d: d["corpus"]["id"])

    L = []
    note, identical, days = window_note(docs)

    L.append("<!-- Genere par scripts/agentic-demand/analyze.py report. Ne pas editer a la main. -->")
    L.append("")
    L.append("## Caractérisation des corpus")
    L.append("")
    L.append(md_table(
        ["Corpus", "Description", "Pays", "Secteur", "Stack", "CDN/WAF frontal",
         "Pages indexables (ordre)", "Format de log", "Fenêtre observée", "Durée (j)",
         "Requêtes retenues", "Lignes illisibles",
         "dont outillage de l'observateur"],
        [[d["corpus"]["id"], d["corpus"]["description"], d["corpus"]["pays"] or NM,
          d["corpus"]["secteur"] or NM, d["corpus"]["stack"] or NM,
          d["corpus"]["cdn"] or "inconnu",
          (d["corpus"]["pages_indexables_ordre"] or NM) + "<br>journal : "
          + fmt_int(d["corpus"].get("distinct_2xx_paths_classic_crawlers"))
          + " chemins distincts servis en 2xx à un moteur classique"
          + (f" (+{fmt_int(d['corpus']['distinct_2xx_paths_capped'])} au-dela du plafond)"
             if d["corpus"].get("distinct_2xx_paths_capped") else ""),
          d["corpus"]["log_format"] or NM,
          f"{d['window']['observed_first']} -> {d['window']['observed_last']}",
          d["window"]["observed_days"] if d["window"]["observed_days"] else NM,
          fmt_int(d["parsing"]["requests"]),
          f"{fmt_int(d['parsing']['lines_unparsed'])} "
          f"({share(d['parsing']['lines_unparsed'], d['parsing']['lines_read'])})",
          share(d["parsing"].get("requests_from_observer_tooling"),
                d["parsing"]["requests"])
          if d["parsing"].get("requests_from_observer_tooling") is not None else NM]
         for d in docs]))
    L.append("")
    L.append(note)
    L.append("")
    for d in docs:
        c = d["corpus"]["cdn"]
        if c == "yes":
            L.append(f"> ⚠️ Corpus {d['corpus']['id']} : journaux pris **côté origine** derrière un "
                     f"cache frontal. Les réponses servies depuis ce cache n'y figurent pas. "
                     f"Tout volume de ce corpus est un **plancher**, jamais un total.")
        elif c == "unknown":
            L.append(f"> ⚠️ Corpus {d['corpus']['id']} : la présence d'un cache frontal n'a pas pu "
                     f"être établie. `inconnu` n'est pas `non` : si un cache existe, les volumes de "
                     f"ce corpus sont un plancher. Ils sont publiés sans correction.")
    L.append("")

    # ---- 1. chemins agentiques -------------------------------------------
    L.append("## 1. Chemins agentiques demandés")
    L.append("")
    L.append(note.splitlines()[0])
    L.append("")
    reference = set(json.load(open(OPERATORS_PATH, encoding="utf-8"))["agentic_paths"])
    all_paths = sorted(reference)
    headers = ["Chemin"]
    for d in docs:
        cid = d["corpus"]["id"]
        headers += [f"{cid} req.", f"{cid} req./j", f"{cid} jours avec demande",
                    f"{cid} UA distincts", f"{cid} codes HTTP"]
    rows = []
    for p in all_paths:
        row = [f"`{p}`"]
        for d in docs:
            e = d["agentic_paths"].get(p)
            dd = d["window"]["observed_days"]
            if e is None:
                # Le chemin n'a jamais ete demande sur ce corpus. C'est un ZERO
                # mesure, pas une absence de mesure : la fenetre a bien tourne.
                row += ["0", "0.00",
                        share(0, d["window"].get("calendar_days_with_traffic")),
                        "0", "aucune requête"]
            else:
                codes = " ".join(f"{k}:{v}" for k, v in e["status_codes"].items())
                row += [fmt_int(e["requests"]), fmt_rate(e["requests"], dd),
                        share(e.get("days_seen", 0),
                              d["window"].get("calendar_days_with_traffic")),
                        fmt_int(e["distinct_uas"]), codes]
        rows.append(row)
    L.append(md_table(headers, rows))
    L.append("")
    L.append("Ce tableau ne porte que les douze chemins de la liste de référence. Un `0` y est "
             "un **zéro mesuré** : la fenêtre a tourné et le chemin n'a jamais été demandé. "
             "Les chemins `/.well-known/*` découverts hors de cette liste sont en 1 bis.")
    L.append("")
    L.append("⚠️ **Lire `jours avec demande` avant les volumes.** Les fenêtres sont de durées "
             "inégales, et une fenêtre longue a mécaniquement plus d'occasions de voir passer une "
             "requête unique qu'une fenêtre courte. Le volume par jour ne corrige pas ça : un "
             "chemin demandé une seule fois sur quatorze jours et un chemin demandé chaque jour "
             "peuvent afficher un `req./j` proche. La part de jours, elle, sépare une demande "
             "récurrente d'un passage unique, et elle se compare entre corpus.")
    L.append("")
    L.append("Première et dernière occurrence, sur les chemins de référence effectivement demandés :")
    L.append("")
    rows = []
    for d in docs:
        for p in sorted(reference):
            e = d["agentic_paths"].get(p)
            if e:
                rows.append([d["corpus"]["id"], f"`{p}`", e["first"], e["last"],
                             fmt_int(e["requests"])])
    L.append(md_table(["Corpus", "Chemin", "Première", "Dernière", "Requêtes"], rows)
             if rows else "_Aucun chemin de référence demandé sur aucun corpus._")
    L.append("")

    # ---- 1bis. /.well-known decouverts -----------------------------------
    L.append("### 1 bis. `/.well-known/*` observés hors liste de référence")
    L.append("")
    L.append("Tous les `/.well-known/*` rencontrés sont comptés, y compris ceux qu'aucune "
             "spécification connue ne définit. Deux regroupements d'AFFICHAGE seulement : les "
             "jetons de validation de certificat (`acme-challenge/<jeton>`) tiennent une seule "
             "ligne, parce qu'une émission de certificat fabrique un chemin unique et jetable ; "
             "le détail intégral reste dans le JSON et en annexe. Les sondes déguisées en jeton "
             "(`acme-challenge/admin.php`) gardent leur ligne.")
    L.append("")
    collapsed_all = {}
    for d in docs:
        agg = Counter()
        variants = Counter()
        for p, n in d["wellknown_discovered"].items():
            if p in reference:
                continue
            c = collapse_acme(p)
            agg[c] += n
            variants[c] += 1
        collapsed_all[d["corpus"]["id"]] = (agg, variants)

    for d in docs:
        cid = d["corpus"]["id"]
        agg, variants = collapsed_all[cid]
        top = agg.most_common(args.top_wellknown)
        shown = sum(n for _, n in top)
        rest_paths = len(agg) - len(top)
        rest_req = sum(agg.values()) - shown
        L.append(f"**Corpus {cid}** : {fmt_int(len(agg))} chemin(s) distinct(s) hors liste de "
                 f"référence, {fmt_int(sum(agg.values()))} requête(s) au total.")
        L.append("")
        rows = [[f"`{p}`", fmt_int(n),
                 fmt_int(variants[p]) if variants[p] > 1 else "1",
                 fmt_rate(n, d["window"]["observed_days"])]
                for p, n in top]
        L.append(md_table(["Chemin", "Requêtes", "Variantes regroupées", "Req./j"], rows)
                 if rows else "_Aucun._")
        if rest_paths > 0:
            L.append("")
            L.append(f"> Coupe d'affichage déclarée : **{fmt_int(rest_paths)} chemin(s) "
                     f"supplémentaire(s)**, totalisant **{fmt_int(rest_req)} requête(s)**, ne sont "
                     f"pas dans ce tableau. Ils figurent tous en annexe (section 8) et dans le JSON.")
        L.append("")

    L.append("#### Chemins portant un vocabulaire d'agent")
    L.append("")
    L.append("Sous-ensemble du tableau précédent, retenu sur une liste positive de jetons "
             "(`mcp`, `agent`, `ai-`, `llms`, `a2a`, `acp`, `openai`, `skills`, `plugin`, "
             "`api-catalog`, `http-message-signatures`). Ce sont des demandes formulées pour une "
             "offre qui, sur ces trois sites, n'existe pas.")
    L.append("")
    tokens = ("mcp", "agent", "ai-", "llms", "a2a", "acp", "openai", "skills",
              "plugin", "api-catalog", "http-message-signatures")
    rows = []
    for d in docs:
        cid = d["corpus"]["id"]
        agg, _ = collapsed_all[cid]
        for p, n in sorted(agg.items(), key=lambda kv: -kv[1]):
            if any(t in p for t in tokens):
                e = d["wellknown_discovered"]
                det = d["agentic_paths"].get(p, {})
                codes = " ".join(f"{k}:{v}" for k, v in det.get("status_codes", {}).items())
                ua_s = det.get("uas_sample") or []
                ua_txt = "<br>".join(f"`{u[:90]}`" for u in ua_s[:3]) or NM
                jour = (det.get("first", "")[:10] + (" -> " + det.get("last", "")[:10]
                        if det.get("last", "")[:10] != det.get("first", "")[:10] else ""))
                rows.append([cid, f"`{p}`", fmt_int(n),
                             fmt_int(det.get("distinct_uas")), codes or NM,
                             jour or NM, ua_txt])
    L.append(md_table(["Corpus", "Chemin", "Requêtes", "UA distincts", "Codes HTTP",
                       "Jour(s)", "Agent(s)"], rows)
             if rows else "_Aucun chemin portant un vocabulaire d'agent n'a été demandé._")
    L.append("")
    L.append("⚠️ Une requête unique par chemin, toutes sous le même nombre restreint d'agents, "
             "se lit comme une **énumération** et non comme une demande répétée. La colonne "
             "`UA distincts` est la seule qui permette de trancher, et elle est publiée pour cela.")
    L.append("")

    # ---- 2. classification ------------------------------------------------
    L.append("## 2. Classification des agents")
    L.append("")
    L.append("Le dénominateur est le total des requêtes retenues du corpus. "
             "`Navigateur présumé` et `Non classé` sont deux bacs distincts et le restent : "
             "le premier regroupe les chaînes qui portent une signature de navigateur et aucun "
             "marqueur de robot, le second tout le reste. Aucun agent n'est rangé par ressemblance.")
    L.append("")
    classes = ["training", "search-index", "user-triggered", "classique",
               "non-classe", "navigateur-presume"]
    headers = ["Classe"] + [f"{d['corpus']['id']} req. (part)" for d in docs] + \
              [f"{d['corpus']['id']} req./j" for d in docs]
    rows = []
    for k in classes:
        row = [CLASS_LABELS[k]]
        for d in docs:
            tot = d["parsing"]["requests"]
            row.append(share(d["classes"]["requests"].get(k, 0), tot))
        for d in docs:
            row.append(fmt_rate(d["classes"]["requests"].get(k, 0), d["window"]["observed_days"]))
        rows.append(row)
    L.append(md_table(headers, rows))
    L.append("")

    L.append("### 2 bis. Détail par agent reconnu")
    L.append("")
    rows = []
    for d in docs:
        tot = d["parsing"]["requests"]
        for label, e in sorted(d["agents"].items(), key=lambda kv: -kv[1]["requests"]):
            rows.append([d["corpus"]["id"], label, CLASS_LABELS[e["class"]],
                         e["operator"] or "non renseigné", fmt_int(e["requests"]),
                         share(e["requests"], tot),
                         fmt_rate(e["requests"], d["window"]["observed_days"]),
                         fmt_int(e["distinct_ips"])])
    L.append(md_table(["Corpus", "Agent", "Classe", "Opérateur", "Requêtes", "Part du corpus",
                       "Req./j", "Adresses distinctes"], rows)
             if rows else "_Aucun agent de la liste positive observé._")
    L.append("")

    L.append("### 2 ter. Chaînes d'agent non classées, publiées telles quelles")
    L.append("")
    for d in docs:
        ps = d["parsing"]
        kept = ps.get("unclassified_ua_kept_distinct")
        shown = len(d["unclassified_user_agents"])
        shown_req = sum(d["unclassified_user_agents"].values())
        total_req = d["classes"]["requests"].get("non-classe", 0)
        # Champ absent d'un JSON produit par une version antérieure : « non
        # mesuré », jamais zéro. Un zéro affirmerait qu'on a compté.
        empty = ps.get("requests_without_user_agent")
        L.append(f"**Corpus {d['corpus']['id']}** : {fmt_int(shown)} chaîne(s) affichée(s), "
                 f"les plus fréquentes, sur **{fmt_int(kept)} chaîne(s) distincte(s) retenues**. "
                 f"Elles couvrent {share(shown_req, total_req)} des requêtes non classées de ce "
                 f"corpus. Le complément se partage entre les chaînes non affichées et "
                 f"**{fmt_int(empty)} requête(s) sans aucune chaîne d'agent**, qui n'ont pas de "
                 f"ligne ici mais restent comptées dans leur classe."
                 + ("" if empty is not None else
                    " Le compteur des requêtes sans agent est absent de ce corpus : il a été "
                    "produit par une version antérieure du script, et l'écart n'est donc pas "
                    "décomposable."))
        L.append("")
        rows = [[f"`{ua}`", fmt_int(n)] for ua, n in d["unclassified_user_agents"].items()]
        L.append(md_table(["Chaîne d'agent", "Requêtes"], rows) if rows
                 else "_Aucune._")
        L.append("")

    # ---- 3. verification d'identite ---------------------------------------
    L.append("## 3. Vérification d'identité")
    L.append("")
    L.append("Quatre sorties, dont trois sont des états de la réalité. "
             "`contrôle indisponible` n'est pas un verdict sur l'agent : c'est l'aveu que la "
             "vérification n'a pas pu s'exécuter ici. Il n'est fondu dans aucune des trois autres. "
             "Le dénominateur de chaque ligne est le nombre de requêtes de cet agent sur ce corpus. "
             "`non renseigné` dans la colonne opérateur signifie qu'aucune entrée d'opérateur n'est "
             "attachée à cet agent dans `operators.json` : la mesure ne détient aucun moyen de "
             "vérification pour lui, et le verdict est donc `non vérifiable` par construction.")
    L.append("")
    rows = []
    for d in docs:
        for label, e in sorted(d["agents"].items(), key=lambda kv: -kv[1]["requests"]):
            idr = e["identity_requests"]
            tot = e["requests"]
            rows.append([
                d["corpus"]["id"], label, e["operator"] or "non renseigné", fmt_int(tot),
                share(idr.get(VERIFIED, 0), tot),
                share(idr.get(SPOOFED, 0), tot),
                share(idr.get(UNVERIFIABLE, 0), tot),
                share(idr.get(UNAVAILABLE, 0), tot),
            ])
    L.append(md_table(["Corpus", "Agent", "Opérateur", "Requêtes",
                       "vérifié", "usurpation présumée", "non vérifiable",
                       "contrôle indisponible"], rows)
             if rows else "_Aucun agent à vérifier._")
    L.append("")
    L.append("Les mêmes verdicts comptés en **adresses distinctes** plutôt qu'en requêtes "
             "(une seule adresse usurpatrice très bavarde ne pèse pas comme une campagne distribuée) :")
    L.append("")
    rows = []
    for d in docs:
        for label, e in sorted(d["agents"].items(), key=lambda kv: -kv[1]["distinct_ips"]):
            ida = e["identity_addresses"]
            tot = e["distinct_ips"]
            rows.append([d["corpus"]["id"], label, fmt_int(tot),
                         share(ida.get(VERIFIED, 0), tot),
                         share(ida.get(SPOOFED, 0), tot),
                         share(ida.get(UNVERIFIABLE, 0), tot),
                         share(ida.get(UNAVAILABLE, 0), tot)])
    L.append(md_table(["Corpus", "Agent", "Adresses distinctes", "vérifié",
                       "usurpation présumée", "non vérifiable", "contrôle indisponible"], rows)
             if rows else "_Aucun agent à vérifier._")
    L.append("")

    L.append("### 3 bis. Concentration, et adresses qui changent d'identité")
    L.append("")
    L.append("Un taux d'usurpation ne se lit pas sans savoir combien de machines le portent. "
             "`Part de la plus bavarde` est la fraction des requêtes usurpées d'un agent émise "
             "par une seule adresse ; à 1.00, tout vient d'une machine. `Blocs distincts` compte "
             "les /24 (v4) et /48 (v6) touchés, sans en publier aucun. "
             "`sans objet` n'est pas `non mesuré` : le contrôle a bien tourné, et il n'a prononcé "
             "aucune usurpation pour cet agent, donc la part n'a pas de dénominateur.")
    L.append("")
    rows = []
    for d in docs:
        for label, e in sorted(d["agents"].items(), key=lambda kv: -kv[1]["requests"]):
            b = e.get("busiest_address_share_of_spoofed")
            rows.append([d["corpus"]["id"], label, fmt_int(e["distinct_ips"]),
                         fmt_int(e.get("distinct_address_blocks")),
                         fmt_int(b["requests"]) if b else "0",
                         fmt_int(b["addresses"]) if b else "0",
                         f"{b['busiest_share']:.2f}" if b
                         else "sans objet (aucune usurpation)"])
    L.append(md_table(["Corpus", "Agent", "Adresses distinctes", "Blocs distincts",
                       "Requêtes usurpées", "Adresses usurpatrices",
                       "Part de la plus bavarde"], rows)
             if rows else "_Aucun agent à vérifier._")
    L.append("")
    L.append("Adresses ayant revendiqué **plusieurs opérateurs distincts** sur la fenêtre. Une "
             "même machine ne peut pas être à la fois chez deux opérateurs : chaque ligne est un "
             "émetteur unique qui a fait tourner ses étiquettes.")
    L.append("")
    rows = []
    for d in docs:
        ic = d.get("identity_cycling") or {}
        rows.append([d["corpus"]["id"],
                     share(ic.get("addresses_claiming_two_or_more_operators", 0),
                           ic.get("addresses_with_any_claim") or None)])
    L.append(md_table(["Corpus", "Adresses cyclant une identité (sur les adresses revendiquant un opérateur)"], rows))
    L.append("")
    rows = []
    for d in docs:
        for combo, n in (d.get("identity_cycling") or {}).get("combinations", {}).items():
            rows.append([d["corpus"]["id"], combo, fmt_int(n)])
    L.append(md_table(["Corpus", "Identités revendiquées par une même adresse", "Adresses"], rows)
             if rows else "_Aucune adresse n'a revendiqué deux opérateurs distincts._")
    L.append("")

    # ---- 4. referents IA ---------------------------------------------------
    L.append("## 4. Trafic de référence IA")
    L.append("")
    L.append("Comptage strictement séparé de celui des robots : ne sont retenues ici que les "
             "requêtes dont la chaîne d'agent porte une signature de navigateur. La dernière "
             "colonne compte les requêtes portant le même référent sous une chaîne d'agent qui "
             "n'est PAS un navigateur ; elles sont exclues du total et publiées à part.")
    L.append("")
    brands = sorted({b for d in docs for b in d["ai_referers"]["visits"]}
                    | {b for d in docs for b in d["ai_referers"]["same_referer_on_non_browser_ua"]})
    if brands:
        headers = ["Source"] + [f"{d['corpus']['id']} visites" for d in docs] + \
                  [f"{d['corpus']['id']} visites/j" for d in docs] + \
                  [f"{d['corpus']['id']} hors navigateur" for d in docs]
        rows = []
        for b in brands:
            row = [b]
            for d in docs:
                row.append(fmt_int(d["ai_referers"]["visits"].get(b, 0)))
            for d in docs:
                row.append(fmt_rate(d["ai_referers"]["visits"].get(b, 0), d["window"]["observed_days"]))
            for d in docs:
                row.append(fmt_int(d["ai_referers"]["same_referer_on_non_browser_ua"].get(b, 0)))
            rows.append(row)
        L.append(md_table(headers, rows))
        L.append("")
        if getattr(args, "public", False):
            # Les corpus sont anonymises par leur FORME, jamais par leur nom. Ce
            # tableau-la est le seul endroit ou l'anonymat ne tient pas : un
            # chemin de contenu reel (slug d'article, reference produit) se
            # recherche, et une seule recherche nomme le site. La coupe est
            # declaree ici plutot que silencieuse, et elle ne porte QUE sur les
            # chemins : le volume par source, la tendance par jour et le
            # comptage hors navigateur restent publies a l'identique.
            withheld = sum(
                (d["ai_referers"].get("landing_pages_withheld") or {})
                .get("paths_withheld", 0)
                for d in docs
            )
            L.append("Pages d'atterrissage : **non publiées.**")
            L.append("")
            L.append("Le tableau des chemins d'atterrissage est retiré de cette version "
                     "publique du document. Les corpus de cette note sont anonymisés par "
                     "leur **forme** — secteur, volume, stack, ordre de grandeur du "
                     "catalogue — et jamais par leur nom. Un chemin d'atterrissage réel "
                     "est un slug d'article ou une référence produit : il se recherche "
                     "tel quel, et une seule recherche suffit à nommer le site. Publier "
                     "ces chemins reviendrait donc à publier les noms que le reste du "
                     "document s'astreint à ne pas écrire, et l'anonymat des trois corpus "
                     "ne tiendrait plus.")
            L.append("")
            L.append("Cette coupe est **déclarée, et bornée aux chemins seuls.** Ce qui "
                     "porte la mesure du trafic de référence IA reste publié à "
                     "l'identique : le nombre de visites par source, la tendance par "
                     "jour, et le comptage des requêtes portant le même référent sous une "
                     "chaîne d'agent qui n'est pas un navigateur. Les JSON de mesure "
                     "publiés à côté de ce document portent la clé "
                     "`ai_referers.landing_pages` vidée et, en regard, "
                     "`ai_referers.landing_pages_withheld` qui compte ce qui a été retiré."
                     + (f" Sur cette mesure : {fmt_int(withheld)} chemin(s) retiré(s)."
                        if withheld else ""))
            L.append("")
        else:
            L.append("Pages d'atterrissage :")
            L.append("")
            rows = []
            for d in docs:
                for b, pages in sorted(d["ai_referers"]["landing_pages"].items()):
                    for p, n in list(pages.items())[:10]:
                        rows.append([d["corpus"]["id"], b, f"`{p}`", fmt_int(n)])
            L.append(md_table(["Corpus", "Source", "Page", "Visites"], rows)
                     if rows else "_Aucune._")
            L.append("")
        L.append("Tendance par jour :")
        L.append("")
        rows = []
        for d in docs:
            for b, byday in sorted(d["ai_referers"]["by_day"].items()):
                rows.append([d["corpus"]["id"], b,
                             " · ".join(f"{k} : {v}" for k, v in byday.items())])
        L.append(md_table(["Corpus", "Source", "Par jour"], rows) if rows else "_Aucune._")
    else:
        L.append("_Aucun référent des six sources suivies n'a été observé sur aucun corpus. "
                 "Zéro mesuré : la fenêtre a bien tourné, la valeur est nulle._")
    L.append("")

    # ---- 5. codes servis ---------------------------------------------------
    L.append("## 5. Codes de statut servis, par classe d'agent")
    L.append("")
    L.append("`1xx` est majoritairement `101 Switching Protocols`. La colonne `code 0` compte les "
             "lignes où le serveur n'a écrit aucun code : le client a fermé la connexion avant "
             "qu'une réponse ne parte. Ce n'est pas un code HTTP et ce n'est pas un échange "
             "abouti, donc il ne se fond ni dans les `1xx` ni dans un bac « autres ».")
    L.append("")
    headers = ["Corpus", "Classe", "Requêtes", "1xx", "2xx", "3xx", "4xx", "5xx",
               "code 0", "hors norme"]
    rows = []
    for d in docs:
        for k in classes:
            fam = d["classes"]["status_families"].get(k, {})
            tot = d["classes"]["requests"].get(k, 0)
            if tot == 0:
                continue
            # `0` n'est pas un code HTTP : nginx l'écrit quand le client a fermé
            # la connexion avant qu'une réponse ne parte. Le fondre dans un bac
            # « autres » avec les 1xx mélangerait un échange abouti et un
            # échange interrompu.
            other = sum(v for kk, v in fam.items()
                        if str(kk) not in ("0", "1", "2", "3", "4", "5"))
            rows.append([d["corpus"]["id"], CLASS_LABELS[k], fmt_int(tot),
                         share(fam.get("1", 0), tot),
                         share(fam.get("2", 0), tot), share(fam.get("3", 0), tot),
                         share(fam.get("4", 0), tot), share(fam.get("5", 0), tot),
                         fmt_int(fam.get("0", 0)), fmt_int(other)])
    L.append(md_table(headers, rows) if rows else "_Aucune requête._")
    L.append("")

    # ---- 6. filtrage ------------------------------------------------------
    L.append("## 6. Filtrage appliqué")
    L.append("")
    L.append("**Aucune requête n'est retirée des comptages ci-dessus.** Les chemins portant une "
             "signature de scanner sont comptés comme les autres, et publiés ici à part pour que "
             "le lecteur puisse décider lui-même. Le critère est une liste positive de motifs de "
             "chemin (`scanner_signatures` dans `operators.json`), jamais une heuristique sur l'agent.")
    L.append("")
    rows = []
    for d in docs:
        for p, n in list(d["scanner_signature_paths"].items())[:20]:
            rows.append([d["corpus"]["id"], f"`{p}`", fmt_int(n)])
    L.append(md_table(["Corpus", "Chemin à signature de scanner", "Requêtes"], rows)
             if rows else "_Aucun chemin à signature de scanner observé._")
    L.append("")
    rows = [[d["corpus"]["id"], label, fmt_int(e["requests_on_scanner_signature_paths"])]
            for d in docs for label, e in sorted(d["agents"].items())
            if e["requests_on_scanner_signature_paths"]]
    L.append("Requêtes vers un chemin à signature de scanner émises sous une chaîne d'agent "
             "revendiquant un opérateur connu :")
    L.append("")
    L.append(md_table(["Corpus", "Agent revendiqué", "Requêtes"], rows) if rows
             else "_Aucune._")
    L.append("")

    # ---- 7. etat de l'outillage -------------------------------------------
    L.append("## 7. État de l'outillage au moment de la mesure")
    L.append("")
    rows = []
    for d in docs:
        vs = d["verification_setup"]
        ps = d["parsing"]
        rows.append([d["corpus"]["id"],
                     "oui" if vs["rdns_enabled"] else "non",
                     ", ".join(vs["missing_range_files"]) or "aucun",
                     fmt_int(len(vs["range_manifest"])),
                     fmt_int(vs.get("rdns_addresses_resolved")),
                     fmt_int(vs.get("rdns_addresses_capped")),
                     fmt_int(ps.get("unclassified_ua_kept_distinct")),
                     fmt_int(ps.get("unclassified_ua_dropped_distinct"))])
    L.append(md_table(["Corpus", "Résolution inverse active", "Référentiels absents",
                       "Référentiels chargés", "Adresses vérifiées",
                       "Adresses au-delà du plafond", "Chaînes d'agent retenues",
                       "Chaînes d'agent au-delà du plafond"], rows))
    L.append("")
    L.append("Les deux dernières paires de colonnes sont des **coupes**, pas des mesures. "
             "Une adresse au-delà du plafond rend `contrôle indisponible` : elle n'est ni "
             "innocentée ni accusée. Une chaîne d'agent au-delà du plafond n'apparaît pas dans "
             "le tableau 2 ter, mais ses requêtes restent comptées dans sa classe.")
    L.append("")
    man = docs[0]["verification_setup"]["range_manifest"]
    if man:
        L.append("Référentiels d'adresses utilisés (une seule copie, partagée par les corpus) :")
        L.append("")
        L.append(md_table(["Référentiel", "URL", "Rapatrié le", "Préfixes", "creationTime déclaré"],
                          [[k, v["url"], v["fetched_at"], fmt_int(v["prefix_count"]),
                            v.get("creation_time_declared") or NM]
                           for k, v in sorted(man.items())]))
    L.append("")

    # ---- 8. annexe : liste integrale --------------------------------------
    L.append("## 8. Annexe. Liste intégrale des `/.well-known/*` observés")
    L.append("")
    L.append("Livrable à part entière : rien n'est coupé ici. Seuls les jetons de validation de "
             "certificat restent regroupés, avec le nombre de variantes qu'ils représentent.")
    L.append("")
    for d in docs:
        cid = d["corpus"]["id"]
        agg, variants = collapsed_all[cid]
        L.append(f"**Corpus {cid}** : {fmt_int(len(agg))} ligne(s).")
        L.append("")
        rows = [[f"`{p}`", fmt_int(n), fmt_int(variants[p])]
                for p, n in sorted(agg.items(), key=lambda kv: (-kv[1], kv[0]))]
        L.append(md_table(["Chemin", "Requêtes", "Variantes regroupées"], rows) if rows else "_Aucun._")
        L.append("")

    text = "\n".join(L) + "\n"

    if args.template:
        # La note se GENERE. Sa prose vit dans un gabarit, ses chiffres viennent
        # du JSON : aucun nombre n'est recopie a la main, donc aucun ne peut
        # deriver de la mesure qui l'a produit.
        tpl = open(args.template, encoding="utf-8").read()
        cdn_rows = []
        if args.cdn_check:
            with open(args.cdn_check, encoding="utf-8") as fh:
                cc = json.load(fh)
            for cid in sorted(cc):
                e = cc[cid]
                cdn_rows.append([cid, ", ".join(e["ranges_files"]),
                                 fmt_int(e["prefixes_loaded"]),
                                 fmt_int(e["requests_examined"]),
                                 fmt_int(e["distinct_addresses"]),
                                 share(e["addresses_in_frontal_ranges"],
                                       e["distinct_addresses"]),
                                 share(e["requests_in_frontal_ranges"],
                                       e["requests_examined"]),
                                 e["checked_at"]])
        cdn_table = (md_table(["Corpus", "Référentiel du frontal", "Préfixes",
                               "Requêtes examinées", "Adresses distinctes",
                               "Adresses dans les plages du frontal",
                               "**Requêtes** dans les plages du frontal", "Contrôlé le"],
                              cdn_rows)
                     if cdn_rows else
                     "_Contrôle non exécuté : aucun résultat n'est publié ici. "
                     "Absence de contrôle n'est pas absence de frontal._")

        subs = {
            "CDN_CHECK": cdn_table,
            "GENERATED_AT": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "CORPUS_IDS": ", ".join(d["corpus"]["id"] for d in docs),
            "TABLES": text,
        }
        for d in docs:
            cid = d["corpus"]["id"]
            w, ps = d["window"], d["parsing"]
            subs[f"{cid}_WINDOW"] = f"{w['observed_first']} -> {w['observed_last']}"
            subs[f"{cid}_DAYS"] = str(w["observed_days"])
            subs[f"{cid}_REQUESTS"] = fmt_int(ps["requests"])
            subs[f"{cid}_UNPARSED"] = fmt_int(ps["lines_unparsed"])
            n = d["corpus"].get("source_count")
            lbl = d["corpus"].get("source_label")
            subs[f"{cid}_SOURCES"] = (f"{lbl} ({n} fichier(s))" if lbl
                                      else f"{n} fichier(s) de journal")
            subs[f"{cid}_CDN"] = {"yes": "oui", "no": "non",
                                  "unknown": "inconnu"}.get(d["corpus"]["cdn"], "inconnu")
        missing = set(re.findall(r"\{\{([A-Z_0-9]+)\}\}", tpl)) - set(subs)
        if missing:
            # Un marqueur non resolu partirait tel quel dans la note publiee.
            print("ECHEC : marqueur(s) inconnu(s) dans le gabarit : "
                  + ", ".join(sorted(missing)), file=sys.stderr)
            return 1
        for k, v in subs.items():
            tpl = tpl.replace("{{" + k + "}}", v)
        text = tpl

    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text)
        print(f"ecrit dans {args.out} ({len(text)} octets)")
    else:
        sys.stdout.write(text)
    return 0


# --------------------------------------------------------------------------

SELFTEST_CASES = [
    ("google", "66.249.65.203", VERIFIED,
     "Googlebot reel : rDNS crawl-*.googlebot.com, confirme par une resolution directe"),
    ("google", "192.0.2.1", SPOOFED,
     "TEMOIN : adresse de documentation (RFC 5737), hors de toute plage Google"),
    ("bing", "157.55.39.1", VERIFIED,
     "dans bingbot.json (157.55.39.0/24)"),
    ("bing", "192.0.2.1", SPOOFED, "TEMOIN"),
    ("anthropic", "192.0.2.1", SPOOFED,
     "TEMOIN : Anthropic publie des plages, l'accusation est donc prononcable"),
    ("meta", "192.0.2.1", UNVERIFIABLE,
     "Meta ne publie aucun moyen : aucune accusation n'est prononcable"),
    ("commoncrawl", "192.0.2.1", UNVERIFIABLE, "TEMOIN : aucun moyen publie"),
    (None, "192.0.2.1", UNVERIFIABLE, "operateur inconnu"),
]


def cmd_selftest(args):
    """Verifie que le harnais fait ce qu'il pretend faire.

    Sans ce passage, rien ne distingue un verificateur qui marche d'un
    verificateur qui rend `non-verifiable` sur tout. Les deux derniers controles
    sont les plus importants : ils prouvent qu'un referentiel ABSENT rend
    `controle-indisponible` et non `usurpation-presumee`, et qu'un ordre de
    classification inverse rangerait Meta-ExternalAgent parmi les navigateurs.
    """
    cfg = json.load(open(OPERATORS_PATH, encoding="utf-8"))
    failures = []

    v = Verifier(cfg, args.ranges, use_rdns=not args.no_rdns, rdns_timeout=6.0)
    if v.missing_range_files:
        print("  note : referentiels absents -> " + ", ".join(sorted(v.missing_range_files)))
    for op, ip, expected, why in SELFTEST_CASES:
        if op and not args.no_rdns:
            got = v.verdict(op, ip)
        elif op:
            got = v.verdict(op, ip)
        else:
            got = v.verdict(op, ip)
        ok = got == expected
        if not ok:
            failures.append((f"verdict {op} ", expected, got, why))
        print(f"  {'ok   ' if ok else 'ECHEC'} verdict {str(op):<12} attendu={expected:<22} obtenu={got:<22} {why}")

    # Un referentiel absent ne doit JAMAIS produire une accusation.
    v_blind = Verifier(cfg, os.path.join(HERE, "_referentiel_inexistant"),
                       use_rdns=False, rdns_timeout=1.0)
    got = v_blind.verdict("openai", "192.0.2.1")
    ok = got == UNAVAILABLE
    if not ok:
        failures.append(("referentiel absent", UNAVAILABLE, got, ""))
    print(f"  {'ok   ' if ok else 'ECHEC'} referentiel absent + rDNS coupe   attendu={UNAVAILABLE:<22} obtenu={got:<22} "
          "un controle qui n'a pas tourne n'accuse personne")

    # L'ordre de classification : la liste positive passe avant l'heuristique.
    c = Classifier(cfg)
    meta_ua = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
               "Chrome/145.0.0.0 Safari/537.36 (compatible; meta-externalagent/1.1)")
    got = c.classify(meta_ua)
    ok = got["klass"] == "training" and got["label"] == "Meta-ExternalAgent"
    if not ok:
        failures.append(("ordre de classification", "training/Meta-ExternalAgent", got, ""))
    print(f"  {'ok   ' if ok else 'ECHEC'} UA Meta deguise en Chrome            attendu=training/Meta-ExternalAgent  "
          f"obtenu={got['klass']}/{got['label']}")

    got = c.classify("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                     "(KHTML, like Gecko) Chrome/151.0.0.0 Safari/537.36")
    ok = got["klass"] == "navigateur-presume"
    if not ok:
        failures.append(("navigateur", "navigateur-presume", got, ""))
    print(f"  {'ok   ' if ok else 'ECHEC'} UA Chrome nu                         attendu=navigateur-presume          "
          f"obtenu={got['klass']}")

    got = c.classify("Mozilla/5.0 (compatible; Googlebot-Image/1.0; +http://www.google.com/bot.html)")
    ok = got["label"] == "Googlebot-Image"
    if not ok:
        failures.append(("specificite", "Googlebot-Image", got, ""))
    print(f"  {'ok   ' if ok else 'ECHEC'} Googlebot-Image avant Googlebot      attendu=Googlebot-Image             "
          f"obtenu={got['label']}")

    # La lecture d'une ligne : un chemin absolu, une chaine de requete, un port.
    line = ('203.0.113.9 - - [21/Aug/2026:17:53:54 +0000] "GET /Llms.txt?x=1 HTTP/2.0" 200 12 '
            '"https://chatgpt.com/c/abc" "Mozilla/5.0 ClaudeBot"')
    rec = parse_line(line)
    ok = rec is not None and path_of(rec["target"]) == "/llms.txt" and rec["status"] == 200
    if not ok:
        failures.append(("lecture de ligne", "/llms.txt + 200", rec, ""))
    print(f"  {'ok   ' if ok else 'ECHEC'} lecture d'une ligne combined         attendu=/llms.txt + 200")

    # Le délai DNS existe-t-il vraiment ? C'est le contrôle qui manquait le
    # 2026-08-23, quand un corpus est resté bloqué quinze minutes sans un mot.
    t0 = time.monotonic()
    r = dns_query("203.65.249.66.in-addr.arpa", "PTR", ["192.0.2.1"], 0.8, attempts=2)
    dt = time.monotonic() - t0
    ok = r is DNS_NO_ANSWER and dt < 4.0
    if not ok:
        failures.append(("délai DNS", "DNS_NO_ANSWER en moins de 4 s", f"{r} en {dt:.1f}s", ""))
    print(f"  {'ok   ' if ok else 'ECHEC'} serveur DNS muet                     "
          f"attendu=DNS_NO_ANSWER, moins de 4 s   obtenu={dt:.1f}s")

    # Un résolveur muet n'accuse personne, y compris pour un opérateur dont le
    # PTR est le SEUL moyen de vérification.
    v_mute = Verifier(cfg, args.ranges, use_rdns=True, rdns_timeout=0.8,
                      nameservers=["192.0.2.1"])
    got = v_mute.verdict("amazon", "203.0.113.7")
    ok = got == UNAVAILABLE
    if not ok:
        failures.append(("résolveur muet", UNAVAILABLE, got, ""))
    print(f"  {'ok   ' if ok else 'ECHEC'} résolveur muet, opérateur en PTR seul "
          f"attendu={UNAVAILABLE:<20} obtenu={got}")

    # Une adresse sans PTR, elle, est un FAIT et non une panne.
    got = v._rdns("203.0.113.7")
    ok = got == ""
    if not ok:
        failures.append(("absence de PTR", "chaîne vide", repr(got), ""))
    print(f"  {'ok   ' if ok else 'ECHEC'} adresse sans PTR (RFC 5737)          "
          f"attendu=un fait, pas une panne       obtenu={'fait' if ok else repr(got)}")

    # Le caviardage : une chaîne d'agent est un livrable, et une chaîne d'agent
    # peut nommer le site mesuré. Les deux doivent tenir ensemble.
    red = make_redactor(["exemple.fr", "Exemple"])
    got = red("http://exemple.fr/wp-admin/install.php")
    ok = got == "http://<site>/wp-admin/install.php"
    if not ok:
        failures.append(("caviardage", "<site>", got, ""))
    print(f"  {'ok   ' if ok else 'ECHEC'} nom du site dans une chaîne d'agent  "
          f"attendu=caviardé                     obtenu={'caviardé' if ok else got}")
    got = make_redactor([])("exemple.fr")
    ok = got == "exemple.fr"
    if not ok:
        failures.append(("caviardage vide", "exemple.fr", got, ""))
    print(f"  {'ok   ' if ok else 'ECHEC'} TÉMOIN : aucun jeton déclaré         "
          f"attendu=chaîne intacte               obtenu={'intacte' if ok else got}")

    # Une part sans denominateur ne rend pas zero.
    ok = share(3, 0) == NM and per_day(5, None) is None
    if not ok:
        failures.append(("denominateur nul", NM, share(3, 0), ""))
    print(f"  {'ok   ' if ok else 'ECHEC'} denominateur nul                     attendu='{NM}'")

    print()
    if failures:
        print(f"{len(failures)} CONTROLE(S) EN ECHEC.", file=sys.stderr)
        return 1
    print("Tous les controles passent.")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    f = sub.add_parser("fetch-ranges", help="rapatrier les referentiels d'adresses publies")
    f.add_argument("--out", default=RANGES_DIR)
    f.add_argument("--timeout", type=float, default=20.0)
    f.set_defaults(func=cmd_fetch_ranges)

    a = sub.add_parser("analyze", help="analyser un corpus")
    a.add_argument("--corpus", required=True, help="identifiant court (A, B, C)")
    a.add_argument("--description", required=True, help="forme du site, jamais son nom")
    a.add_argument("--input", nargs="+", required=True)
    a.add_argument("--out", required=True)
    a.add_argument("--pays", default=None)
    a.add_argument("--secteur", default=None)
    a.add_argument("--stack", default=None)
    a.add_argument("--cdn", choices=["yes", "no", "unknown"], default="unknown")
    a.add_argument("--pages-indexables", default=None,
                   help="ordre de grandeur, en clair (ex: '~10^2', '~10^5')")
    a.add_argument("--log-format", default=None, help="étiquette libre du format lu")
    a.add_argument("--source-label", default=None,
                   help="description NEUTRE des fichiers lus ; leurs noms ne sont jamais publiés")
    a.add_argument("--self-ua", default=None,
                   help="fragment de chaîne d'agent identifiant l'outillage de l'observateur ; "
                        "ces requêtes sont comptées à part et publiées, jamais retirées")
    a.add_argument("--redact", nargs="+", default=[],
                   help="jetons nommant le site (domaine, marque) : retirés de toute chaîne "
                        "écrite dans le JSON, chaînes d'agent comprises")
    a.add_argument("--window-from", default=None, help="ISO UTC inclus, ex 2026-08-21T00:00:00")
    a.add_argument("--window-to", default=None, help="ISO UTC exclu")
    a.add_argument("--no-rdns", action="store_true",
                   help="desactive la resolution inverse ; les operateurs qui n'ont "
                        "que ce moyen rendront `controle-indisponible`")
    a.add_argument("--rdns-timeout", type=float, default=2.5,
                   help="délai UDP réel par tentative ; deux tentatives par serveur")
    a.add_argument("--rdns-workers", type=int, default=24)
    a.add_argument("--ranges", default=RANGES_DIR)
    a.add_argument("--top-unclassified", type=int, default=40)
    a.add_argument("--max-distinct-paths", type=int, default=2000000,
                   help="plafond memoire sur les chemins distincts comptes ; "
                        "le depassement est compte et publie")
    a.add_argument("--max-distinct-ua", type=int, default=150000,
                   help="plafond memoire sur les chaines d'agent distinctes retenues ; "
                        "ce qui est coupe est compte et publie")
    a.add_argument("--rdns-max", type=int, default=25000,
                   help="plafond d'adresses verifiees ; au-dela le verdict est "
                        "`controle-indisponible`, jamais une accusation")
    a.set_defaults(func=cmd_analyze)

    k = sub.add_parser("cdn-check",
                       help="le journal porte-t-il l'adresse du client ou celle du frontal ?")
    k.add_argument("--corpus", required=True)
    k.add_argument("--input", nargs="+", required=True)
    k.add_argument("--ranges-file", nargs="+", required=True,
                   help="fichiers de CIDR du frontal, un par ligne")
    k.add_argument("--sample", type=int, default=400000,
                   help="nombre de requêtes lues ; 0 pour tout lire")
    k.add_argument("--out", default=None, help="JSON cumulatif, une clé par corpus")
    k.set_defaults(func=cmd_cdn_check)

    c = sub.add_parser("check-note",
                       help="refuser une note qui publierait une adresse ou un nom interdit")
    c.add_argument("--input", required=True)
    c.add_argument("--forbid", nargs="*", default=[],
                   help="chaînes qui ne doivent apparaître nulle part (noms de site, marques)")
    c.set_defaults(func=cmd_check_note)

    t = sub.add_parser("selftest", help="verifier le harnais avant de croire un chiffre")
    t.add_argument("--ranges", default=RANGES_DIR)
    t.add_argument("--no-rdns", action="store_true")
    t.set_defaults(func=cmd_selftest)

    r = sub.add_parser("report", help="assembler les tableaux comparatifs")
    r.add_argument("--input", nargs="+", required=True)
    r.add_argument("--out", default=None)
    r.add_argument("--cdn-check", default=None,
                   help="JSON produit par `cdn-check` ; alimente le marqueur {{CDN_CHECK}}")
    r.add_argument("--template", default=None,
                   help="gabarit de note ; {{TABLES}} recoit les tableaux, et les marqueurs "
                        "{{<CORPUS>_WINDOW|_DAYS|_REQUESTS|_UNPARSED|_SOURCES|_CDN}} les chiffres. "
                        "Un marqueur inconnu fait echouer la generation.")
    r.add_argument("--public", action="store_true",
                   help="version publiable : OMET le tableau des pages d'atterrissage de la "
                        "section 4 et le remplace par la declaration de la coupe. Les chemins "
                        "d'atterrissage sont des slugs d'articles et des references produit ; "
                        "ils nommeraient des corpus anonymises par leur seule forme. Le nombre "
                        "de visites par source, la tendance par jour et le comptage hors "
                        "navigateur restent publies a l'identique.")
    r.add_argument("--top-wellknown", type=int, default=30,
                   help="lignes affichees en section 1 bis ; la coupe est declaree dans le tableau")
    r.set_defaults(func=cmd_report)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
