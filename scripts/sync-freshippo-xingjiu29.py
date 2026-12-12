"""Convert xingjiu29's Loon module and sync its original response script."""
import hashlib
import json
import re
import subprocess
import tempfile
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "xingjiu29/Freshippo"
STEM = "hema-xingjiu29-adblock"
MODULE = ROOT / f"{STEM}.yaml"
SCRIPT = ROOT / f"{STEM}.js"
BASE = ROOT / "scripts/freshippo-xingjiu29-base.json"
STATUS = ROOT / "hema-xingjiu29-sync-status.json"
ADAPTER = ROOT / "scripts/freshippo-xingjiu29-adapter.js"
RAW = "https://raw.githubusercontent.com/"
SWITCHES = {"mine_hide_member_card": "会员卡", "mine_hide_toolbar": "常用工具栏"}
MISSING = object()


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "egern-upstream-sync"})
    with urllib.request.urlopen(request, timeout=25) as response:
        content = response.read(500001)
    if not content or len(content) > 500000:
        raise ValueError("Invalid upstream file size")
    return content.decode("utf-8-sig")


def convert(plugin):
    sections = {"": []}
    section = ""
    for line in plugin.splitlines():
        line = line.strip()
        if re.fullmatch(r"\[\w+\]", line):
            section = line[1:-1]
            sections.setdefault(section, [])
        elif line and (not line.startswith("#") or line.startswith("#!")):
            sections[section].append(line)
    if set(sections) != {"", "Argument", "Script", "MitM"}:
        raise ValueError("Unexpected Loon sections")
    meta = dict(re.findall(r"^#!(\w+)\s*=\s*(.+)$", "\n".join(sections[""]), re.M))
    defaults = {}
    for line in sections["Argument"]:
        key, value = re.fullmatch(r"(\w+)\s*=\s*switch,(true|false),.*", line).groups()
        defaults[key] = value
    if defaults.keys() != SWITCHES.keys():
        raise ValueError("Unexpected upstream switches")
    rules = {}
    for line in sections["Script"]:
        match, options = re.fullmatch(r"http-response\s+(\S+)\s+(.+)", line).groups()
        fields = dict(part.split("=", 1) for part in re.split(r",\s+(?=[\w-]+=)", options))
        if set(fields) - {"script-path", "requires-body", "binary-body-mode", "timeout", "argument", "tag"}:
            raise ValueError("Unexpected Loon script setting")
        if fields["script-path"] != RAW + SOURCE + "/refs/heads/main/Freeshippo.js":
            raise ValueError("Unexpected upstream script URL")
        match = match.replace(r"\/", "/")
        match = "(?i)" + match.removesuffix("/") + r"(?:/|\?|$)"
        re.compile(match)
        if match in rules:
            raise ValueError("Duplicate response match")
        rule = {
            "name": fields["tag"], "match": match,
            "script_url": RAW + f"huangkouping/egern/main/{SCRIPT.name}?v=native-1",
            "body_required": {"true": True, "false": False}[fields["requires-body"]],
            "binary_body": {"true": True, "false": False}[fields["binary-body-mode"]],
            "timeout": int(fields["timeout"]), "update_interval": 21600,
            "max_size": 8 * 1024 * 1024,
        }
        if "argument" in fields:
            if fields["argument"] != "[" + ",".join("{" + key + "}" for key in SWITCHES) + "]":
                raise ValueError("Unexpected Loon argument mapping")
            rule["env"] = {key: "{{{" + key + "}}}" for key in SWITCHES}
        rules[match] = {"http_response": rule}
    if not rules or len(sections["MitM"]) != 1:
        raise ValueError("Missing response rules or MITM host")
    hosts = re.fullmatch(r"hostname\s*=\s*(.+)", sections["MitM"][0])[1].split(",")
    hosts = {host.strip(): True for host in hosts}
    if not all(re.fullmatch(r"[a-zA-Z0-9.-]+\.freshippo\.com", host) for host in hosts):
        raise ValueError("Unexpected MITM hostname")
    return {
        "name": "盒马去广告（xingjiu29 版）🅗",
        "description": "开屏广告过滤，精简首页、搜索页、购物车和我的页。会员卡与常用工具栏可分别设置。\n原作者 xingjiu29，huangkouping 适配 Egern 原生响应脚本，每 6 小时同步。",
        "author": "xingjiu29（原作者），huangkouping（Egern 适配）",
        "homepage": "https://github.com/" + SOURCE,
        "icon": meta["icon"],
        "compat_arguments": defaults,
        "compat_arguments_desc": "\n".join(f"{key}：设为 false 可恢复{label}。" for key, label in SWITCHES.items()),
        "compat_arguments_schema": {
            key: {"name": f"隐藏{label}", "description": f"设为 false 可恢复{label}。",
                  "default_value": defaults[key], "options": ["true", "false"]}
            for key, label in SWITCHES.items()
        },
        "scriptings": rules,
        "mitm": {"hostnames": hosts},
    }


def merge(base, local, incoming, path="module"):
    if local == base:
        return incoming
    if incoming == base or local == incoming:
        return local
    if all(isinstance(value, dict) for value in (base, local, incoming)):
        result = {}
        for key in dict.fromkeys([*local, *incoming, *base]):
            value = merge(base.get(key, MISSING), local.get(key, MISSING),
                          incoming.get(key, MISSING), f"{path}.{key}")
            if value is not MISSING:
                result[key] = value
        return result
    raise ValueError(f"Concurrent changes at {path}")


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def current_module():
    data = yaml.safe_load(MODULE.read_text())
    data["description"] = re.sub(r"\n更新时间：[^\n]+$", "", data["description"])
    data["scriptings"] = {next(iter(rule.values()))["match"]: rule for rule in data["scriptings"]}
    data["mitm"]["hostnames"] = dict.fromkeys(data["mitm"]["hostnames"]["includes"], True)
    return data


def validate_script(base, local, incoming):
    with tempfile.TemporaryDirectory() as temp:
        previous, published, latest = (Path(temp) / name for name in ("base.js", "local.js", "latest.js"))
        for file, text in [(previous, base), (published, local), (latest, incoming)]:
            file.write_text(text)
        subprocess.run(["node", "--check", latest], check=True, timeout=15)
        merged = subprocess.run(["git", "merge-file", "-p", published, previous, latest],
                                check=True, capture_output=True, text=True, timeout=15).stdout
        published.write_text(merged)
        subprocess.run(["node", "--check", published], check=True, timeout=15)
        return merged


def synchronize():
    now = datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(timespec="seconds")
    status = json.loads(STATUS.read_text()) if STATUS.exists() else {}
    status["last_checked"] = now
    try:
        ref = json.loads(fetch(f"https://api.github.com/repos/{SOURCE}/commits/main"))["sha"]
        if not re.fullmatch(r"[0-9a-f]{40}", ref):
            raise ValueError("Invalid upstream commit")
        status["checked_upstream_commit"] = ref
        incoming = convert(fetch(f"{RAW}{SOURCE}/{ref}/Freshippo.plugin"))
        upstream_js = fetch(f"{RAW}{SOURCE}/{ref}/Freeshippo.js")
        base = json.loads(BASE.read_text()) if BASE.exists() else None
        local = current_module() if base else None
        published = SCRIPT.read_text() if base else ""
        prefix, suffix = ADAPTER.read_text().split("// UPSTREAM_SCRIPT\n")
        if published.startswith(prefix) and published.endswith(suffix):
            local_js = published[len(prefix):-len(suffix)]
        else:
            local_js = published if base else upstream_js
        module = merge(base["module"], local, incoming) if base else incoming
        merged_script = validate_script(base["script"] if base else upstream_js, local_js, upstream_js)
        code = prefix + merged_script + suffix
        subprocess.run(["node", "--input-type=module", "--check"], input=code, text=True,
                       check=True, timeout=15)
        if not module["scriptings"] or not module["mitm"]["hostnames"]:
            raise ValueError("Empty merged rules")
        for match, entry in module["scriptings"].items():
            re.compile(match)
            if entry["http_response"]["match"] != match:
                raise ValueError("Mismatched response expression")
        if module != local or code != published:
            stamp = now[:16].replace("T", " ")
            status["last_updated"] = stamp
            module = {**module, "description": module["description"] + f"\n更新时间：{stamp}（同步成功）",
                      "scriptings": list(module["scriptings"].values()),
                      "mitm": {**module["mitm"], "hostnames": {"includes": list(module["mitm"]["hostnames"])}}}
            output = yaml.safe_dump(module, allow_unicode=True, sort_keys=False, width=1000)
            yaml.safe_load(output)
            SCRIPT.write_text(code)
            MODULE.write_text(output)
        write_json(BASE, {"module": incoming, "script": upstream_js})
        status.update(status="ok", upstream_commit=ref, script_sha256=hashlib.sha256(code.encode()).hexdigest())
        status.pop("error", None)
    except Exception as error:
        status.update(status="error", error=str(error))
        raise
    finally:
        write_json(STATUS, status)


if __name__ == "__main__":
    synchronize()
