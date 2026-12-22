#!/usr/bin/env python3
"""Convert ALL MetaCubeX/meta-rules-dat geosite/geoip lists to Shadowrocket format.

Output:
  rules/geosite/<name>.list  - every geosite category
  rules/geoip/<name>.list    - every geoip category
  rules/<name>.list          - convenience merged sets (private/telegram/meta/...)
"""
import os, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "rules")
SRC = "https://github.com/MetaCubeX/meta-rules-dat.git"

MERGED = {
    "private": (["private"], ["private"], [], []),
    "apple": (["apple"], [], [], []),
    "telegram": (["telegram"], ["telegram"], [], []),
    "google": (["google"], [], [], []),
    "youtube": (["youtube"], [], [], []),
    "meta": (["meta"], [], ["museai.com", "ecto1.ai", "ecto1usercontent.com", "hatch.club"], ["node.hatch.one"]),
    "twitter": (["twitter"], [], [], []),
    "github": (["github"], [], [], []),
    "ai": (["category-ai-!cn"], [], [], []),
}

def conv_domain(line):
    line = line.strip().strip("'\"")
    if not line or line.startswith("#"):
        return None
    if line.startswith("+."):
        return f"DOMAIN-SUFFIX,{line[2:]}"
    if line.startswith("."):
        return f"DOMAIN-SUFFIX,{line[1:]}"
    return f"DOMAIN,{line}"

def conv_ip(line):
    line = line.strip().strip("'\"")
    if not line or line.startswith("#"):
        return None
    return f"IP-CIDR6,{line},no-resolve" if ":" in line else f"IP-CIDR,{line},no-resolve"

def convert_file(path, conv):
    rules = set()
    with open(path, encoding="utf-8", errors="ignore") as f:
        for line in f:
            r = conv(line)
            if r:
                rules.add(r)
    return sorted(rules)

def write_rules(path, title, rules):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"# {title} - converted from MetaCubeX/meta-rules-dat\n")
        f.write("\n".join(rules) + "\n")

def main():
    tmp = tempfile.mkdtemp()
    try:
        subprocess.run(["git", "clone", "--depth", "1", "--branch", "meta",
                        "--filter=blob:none", "--sparse", SRC, tmp + "/src"],
                       check=True, capture_output=True)
        subprocess.run(["git", "-C", tmp + "/src", "sparse-checkout", "set", "geo"],
                       check=True, capture_output=True)
        geo = os.path.join(tmp, "src", "geo")
        if os.path.isdir(OUT):
            shutil.rmtree(OUT)
        total = 0
        cache = {}
        for kind, conv in (("geosite", conv_domain), ("geoip", conv_ip)):
            src_dir = os.path.join(geo, kind)
            names = sorted(f[:-5] for f in os.listdir(src_dir) if f.endswith(".list"))
            for name in names:
                rules = convert_file(os.path.join(src_dir, name + ".list"), conv)
                cache[(kind, name)] = rules
                write_rules(os.path.join(OUT, kind, name + ".list"), f"{kind}/{name}", rules)
            print(kind, len(names), "categories")
            total += len(names)
        for name, (sites, ips, extra_sfx, extra_exact) in MERGED.items():
            rules = set()
            for s in sites:
                rules.update(cache[("geosite", s)])
            for s in ips:
                rules.update(cache[("geoip", s)])
            rules.update(f"DOMAIN-SUFFIX,{d}" for d in extra_sfx)
            rules.update(f"DOMAIN,{d}" for d in extra_exact)
            rules = sorted(rules)
            if len(rules) < 10:
                sys.exit(f"{name}: too few rules {len(rules)}")
            write_rules(os.path.join(OUT, name + ".list"), name, rules)
            print("merged", name, len(rules))
        print("total categories", total)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    main()
