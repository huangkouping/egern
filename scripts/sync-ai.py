#!/usr/bin/env python3
# US 规则同步：AI + Google Voice
import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from urllib.request import Request, urlopen

AI_UPSTREAM = "https://kelee.one/Tool/Loon/Lsr/AI.lsr"
DDGK_AI_UPSTREAM = "https://ddgksf2013.top/filter/Ai.yaml"
GOOGLEVOICE_UPSTREAM = "https://github.com/blackmatrix7/ios_rule_script/raw/master/rule/Loon/GoogleVoice/GoogleVoice.list"
OPENAI_UPSTREAM = "https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Loon/OpenAI/OpenAI.list"
GEMINI_UPSTREAM = "https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Loon/Gemini/Gemini.list"
PAYPAL_UPSTREAM = "https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Loon/PayPal/PayPal.list"
OUTPUT = Path("us.list")
UPDATED_PREFIX = "# 规则内容更新时间："

EXTRA_AI_RULES = [
    # Cue / Manus（DOMAIN-SUFFIX 同时覆盖主域名及全部子域名）
    "DOMAIN-SUFFIX,cue.im",
    "DOMAIN-SUFFIX,manus.im",
    # Midjourney
    "DOMAIN-SUFFIX,midjourney.com",
    "DOMAIN-SUFFIX,midjourneycdn.com",
    # Runway
    "DOMAIN-SUFFIX,runwayml.com",
    "DOMAIN-SUFFIX,runwayml.cloud",
    # ElevenLabs
    "DOMAIN-SUFFIX,elevenlabs.io",
    # Suno
    "DOMAIN-SUFFIX,suno.com",
    # Cursor
    "DOMAIN-SUFFIX,cursor.com",
    "DOMAIN-SUFFIX,cursor.sh",
    # Character.AI
    "DOMAIN-SUFFIX,character.ai",
    # Ideogram
    "DOMAIN-SUFFIX,ideogram.ai",
    # Leonardo
    "DOMAIN-SUFFIX,leonardo.ai",
    # Replit
    "DOMAIN-SUFFIX,replit.com",
    "DOMAIN-SUFFIX,replit.dev",
    # Luma
    "DOMAIN-SUFFIX,lumalabs.ai",
    # Pika
    "DOMAIN-SUFFIX,pika.art",
    # Gamma
    "DOMAIN-SUFFIX,gamma.app",
    # Cohere
    "DOMAIN-SUFFIX,cohere.com",
    "DOMAIN-SUFFIX,cohere.ai",
]

RAKSMART_RULES = [
    # RakSmart 官网、客户中心及所有 raksmart.com 子域名
    "DOMAIN-SUFFIX,raksmart.com",
]

EBAY_RULES = [
    "DOMAIN-SUFFIX,ebay.com",
]

REDPOCKET_RULES = [
    "DOMAIN-SUFFIX,redpocket.com",
    "DOMAIN-SUFFIX,redpocketmobile.com",
    "DOMAIN-SUFFIX,goredpocket.com",
]

MUSE_RULES = [
    "DOMAIN-SUFFIX,meta.ai",
    "DOMAIN-SUFFIX,ai.meta.com",
    "DOMAIN-SUFFIX,muse.com",
    "DOMAIN-SUFFIX,muse.ai",
    "DOMAIN,api.meta.ai",
    "DOMAIN,graph.meta.ai",
    "DOMAIN,www.meta.ai",
    "DOMAIN-KEYWORD,meta-ai",
    "DOMAIN-KEYWORD,metaai",
]

def fetch(url, referer=None):
    headers = {
        "User-Agent": "Loon/852 CFNetwork/3860.300.31 Darwin/25.2.0",
        "Accept": "*/*",
        "Accept-Language": "zh-CN,zh-Hans;q=0.9",
        "Cache-Control": "no-cache",
    }
    if referer:
        headers["Referer"] = referer
    req = Request(url, headers=headers)
    with urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8-sig")

# Sentry 为共享诊断服务，由 custom-direct.list 负责直连。
# 对所有同步源执行排除，避免后续更新重新引入美国分流。
def is_direct_only_rule(line):
    parts = [part.strip() for part in line.split(",")]
    if len(parts) < 2 or parts[0].upper() not in {"DOMAIN", "DOMAIN-SUFFIX"}:
        return False
    host = parts[1].lower().rstrip(".")
    return host == "sentry.io" or host.endswith(".sentry.io")

def rule_key(line):
    """判重键：忽略逗号后空格与大小写，避免同一条规则被当成两条。"""
    return re.sub(r"\s*,\s*", ",", line).strip().lower()

def collect(raw, seen):
    rules = []
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or line in {"payload:", "rules:"}:
            continue
        if line.startswith("- "):
            line = line[2:].strip()
        if is_direct_only_rule(line):
            continue
        key = rule_key(line)
        if key not in seen:
            seen.add(key)
            rules.append(line)
    return rules

seen = set()
ai_rules = collect(fetch(AI_UPSTREAM, "https://kelee.one/"), seen)
ddgk_ai_rules = collect(fetch(DDGK_AI_UPSTREAM, "https://ddgksf2013.top/"), seen)
openai_rules = collect(fetch(OPENAI_UPSTREAM), seen)
gemini_rules = collect(fetch(GEMINI_UPSTREAM), seen)
googlevoice_rules = collect(fetch(GOOGLEVOICE_UPSTREAM, "https://github.com/"), seen)

paypal_raw = fetch(PAYPAL_UPSTREAM)
paypal_source = [line.strip() for line in paypal_raw.splitlines()
                 if line.strip() and not line.strip().startswith("#")]
paypal_keys = {line.replace(" ", "").lower() for line in paypal_source}
if len(paypal_keys) < 100 or not {"domain-suffix,paypal.com", "domain-suffix,paypalobjects.com"} <= paypal_keys:
    raise RuntimeError("PayPal upstream incomplete")
existing_keys = {line.replace(" ", "").lower() for line in seen}
paypal_rules = []
for rule in paypal_source:
    key = rule.replace(" ", "").lower()
    if key not in existing_keys and not is_direct_only_rule(rule):
        existing_keys.add(key)
        seen.add(key)
        paypal_rules.append(rule)

custom_rules = []
for rule in EXTRA_AI_RULES + MUSE_RULES + RAKSMART_RULES + EBAY_RULES + REDPOCKET_RULES:
    key = rule_key(rule)
    if not is_direct_only_rule(rule) and key not in seen:
        seen.add(key)
        custom_rules.append(rule)

now = datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y-%m-%d %H:%M:%S")

lines = [
    "# Ai&US规则集🅗",
    "# 本文件由 GitHub Actions 自动同步生成，请勿直接编辑",
    f"{UPDATED_PREFIX}{now}",
    f"# AI 上游：{AI_UPSTREAM}",
    f"# DDGKSF AI 上游：{DDGK_AI_UPSTREAM}",
    f"# Google Voice 上游：{GOOGLEVOICE_UPSTREAM}",
    f"# OpenAI 上游：{OPENAI_UPSTREAM}",
    f"# Gemini 上游：{GEMINI_UPSTREAM}",
    f"# PayPal 上游：{PAYPAL_UPSTREAM}",
    '# 使用方法：在 Egern 中订阅本文件，并将策略设置为“美国节点”或你的 US 策略组',
    "# 直连排除：sentry.io 及其子域名（由直连规则集处理）",
    "# 同步策略：可莉 AI + DDGKSF AI（统一排重）+ 海外主流 AI 补充 + Muse + Google Voice + RakSmart + eBay + PayPal + RedPocket",
    "",
    "# ===== AI 服务（可莉上游同步） =====",
    *ai_rules,
    "",
    "# ===== DDGKSF AI 补充（已与可莉排重） =====",
    *ddgk_ai_rules,
    "",
    "# ===== Blackmatrix7 OpenAI 补充（排重） =====",
    *openai_rules,
    "",
    "# ===== Blackmatrix7 Gemini 补充（排重） =====",
    *gemini_rules,
    "",
    "# ===== 海外主流 AI + Muse 自定义补充规则 =====",
    *[rule for rule in custom_rules if rule not in RAKSMART_RULES + EBAY_RULES + REDPOCKET_RULES],
    "",
    "# ===== RakSmart（官网、客户中心及全部子域名） =====",
    *[rule for rule in RAKSMART_RULES if rule in custom_rules],
    "",
    "# ===== eBay =====",
    *[rule for rule in EBAY_RULES if rule in custom_rules],
    "",
    "# ===== PayPal（Blackmatrix7 上游同步，排重） =====",
    *paypal_rules,
    "",
    "# ===== RedPocket Mobile（红包卡） =====",
    *[rule for rule in REDPOCKET_RULES if rule in custom_rules],
    "",
    "# ===== Google Voice（Blackmatrix7 上游同步） =====",
    *googlevoice_rules,
    "",
]
new_content = "\n".join(lines).encode("utf-8")
if OUTPUT.exists():
    old_lines = OUTPUT.read_bytes().split(b"\n")
    new_lines = new_content.split(b"\n")
    if (len(old_lines) > 2 and old_lines[2].startswith(UPDATED_PREFIX.encode("utf-8"))
            and old_lines[:2] == new_lines[:2] and old_lines[3:] == new_lines[3:]):
        print("规则内容没有变化，保留原更新时间")
        raise SystemExit(0)
OUTPUT.write_bytes(new_content)
print(
    f"已生成 {OUTPUT}：AI {len(ai_rules)} 条，"
    f"DDGKSF 去重后新增 {len(ddgk_ai_rules)} 条，自定义 {len(custom_rules)} 条，"
    f"OpenAI {len(openai_rules)} 条，Gemini {len(gemini_rules)} 条，Google Voice {len(googlevoice_rules)} 条"
)
