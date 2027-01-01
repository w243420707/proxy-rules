#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 Xray 路由规则用到的 geosite / geoip 标签，导出成 Shadowrocket 可用的规则。

流程：
1. 下载 v2fly/domain-list-community 最新 dlc.dat（geosite）与 v2fly/geoip 最新 geoip.dat
2. 调用 v2dat 把 geosite 的 private / cn / category-ads-all / category-ai-!cn
   以及 geoip 的 private 解包成纯文本
3. 转换规则类型：
   - domain（无前缀） -> DOMAIN-SUFFIX
   - full:xxx        -> DOMAIN
   - keyword:xxx     -> DOMAIN-KEYWORD
   - regexp:xxx      -> Shadowrocket 不支持正则域名规则，丢弃并写进说明
4. 生成：
   - shadowrocket/rules/{private,cn,ads,ai}.list   RULE-SET 规则集（行内不带策略）
   - shadowrocket/rules/private-ip.list            geoip:private 的 IP-CIDR 规则集
   - shadowrocket/rules/hongguo.list               红果短剧精准去广告（手工维护，本脚本只读取不覆盖）
   - shadowrocket/rules/fanqie.list                番茄小说精准去广告（手工维护，本脚本只读取不覆盖）
   - shadowrocket/shadowrocket.conf                主配置（远程引用上面 6 个规则集）
   - shadowrocket/shadowrocket-inline.conf         全量内联版（不依赖远程，直接导入）
   - README.md 内 STATS 区块

两份配置都带 [Proxy Group]：
- 「日常代理」：url-test 自动选延迟最低节点，FINAL 指向它
- 「AI分组」：url-test，仅收名称命中 美国/新加坡/英国/德国/DE/US 的节点，AI 规则指向它

加 --bump 时：仅当规则内容真的变化才递增 VERSION 并追加 Changelog（CI 用）。
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / ".cache"
RULES_DIR = ROOT / "shadowrocket" / "rules"
# 手工维护的精确域名清单：只读取不覆盖，生成时按此顺序插在 ads 之后、cn 之前。
# (清单名, 标题, 统计表来源列)
CUSTOM_LISTS = [
    ("hongguo", "红果短剧精准去广告", "手工维护（红果短剧）"),
    ("fanqie", "番茄小说精准去广告", "手工维护（番茄小说）"),
]

CIRCLED = "①②③④⑤⑥⑦⑧⑨⑩"
CONF_REMOTE = ROOT / "shadowrocket" / "shadowrocket.conf"
CONF_INLINE = ROOT / "shadowrocket" / "shadowrocket-inline.conf"
VERSION_FILE = ROOT / "VERSION"
README_FILE = ROOT / "README.md"

GEOSITE_URL = "https://github.com/v2fly/domain-list-community/releases/latest/download/dlc.dat"
GEOIP_URL = "https://github.com/v2fly/geoip/releases/latest/download/geoip.dat"

RAW_BASE = "https://raw.githubusercontent.com/w243420707/proxy-rules/main"

# (geosite 标签, 规则集文件名, Shadowrocket 策略)
GEOSITE_TAGS = [
    ("private", "private", "DIRECT"),
    ("cn", "cn", "DIRECT"),
    ("category-ads-all", "ads", "REJECT"),
    ("category-ai-!cn", "ai", "PROXY"),
]

CST = timezone(timedelta(hours=8))
VALID_VALUE = re.compile(r"^[A-Za-z0-9.*_-]+$")

GENERAL = """\
[General]
# 基础行为（可按需修改；本配置不含节点，请在 Shadowrocket 内自行添加或订阅）
bypass-system = true
skip-proxy = 127.0.0.1, 192.168.0.0/16, 10.0.0.0/8, 172.16.0.0/12, 100.64.0.0/10, 169.254.0.0/16, localhost, *.local
tun-excluded-routes = 10.0.0.0/8, 127.0.0.0/8, 169.254.0.0/16, 172.16.0.0/12, 192.0.0.0/24, 192.0.2.0/24, 192.88.99.0/24, 192.168.0.0/16, 198.18.0.0/15, 198.51.100.0/24, 203.0.113.0/24, 224.0.0.0/4, 255.255.255.255/32, fc00::/7, fe80::/10, ff00::/8
# 对应原 Xray 的 DNS 模块：inboundTag direct-dns-1/2 走直连解析、dns-module 走代理解析
dns-server = https://doh.pub/dns-query, https://dns.alidns.com/dns-query, 223.5.5.5, 119.29.29.29
fallback-dns-server = system
ipv6 = true
prefer-ipv6 = false
dns-direct-system = false
private-ip-answer = true
"""

PROXY_GROUP_NAME = "日常代理"
AI_GROUP_NAME = "AI分组"

# 日常代理按关键词筛节点：美国 / 新加坡 / 英国 / 德国 / admin，或独立英文词 DE / US；
# 仍排除订阅里的流量/到期提示类信息节点。
PROXY_GROUP_FILTER = (
    r"(?i)(?=.*(美国|新加坡|英国|德国|(?<![a-z])de(?![a-z])|(?<![a-z])us(?![a-z])|admin))"
    r"^((?!(剩余|到期|流量|套餐|官网|重置|expire|traffic)).)*$"
)

# AI 分组：只收名字命中这些关键词的节点，再在组内 url-test 自动选延迟最低。
# `de` / `us` 前后限制为非英文字母，避免误伤 node / plus 这类单词；`(?i)` 忽略大小写。
AI_GROUP_FILTER = r"(?i)(美国|新加坡|英国|德国|(?<![a-z])de(?![a-z])|(?<![a-z])us(?![a-z]))"

# Shadowrocket 代理分组：url-test 自动选延迟最低的节点。
PROXY_GROUP = f"""\
[Proxy Group]
# {PROXY_GROUP_NAME}：名称含 美国/新加坡/英国/德国/admin 或独立 DE/US 的节点（排除 剩余/到期/流量 等提示节点），组内选延迟最低
{PROXY_GROUP_NAME} = url-test,policy-regex-filter={PROXY_GROUP_FILTER},interval=600,timeout=5,tolerance=50,url=http://www.gstatic.com/generate_204
# {AI_GROUP_NAME}：仅名称含 美国/新加坡/英国/德国 或独立 DE/US 的节点，组内自动测速选最低
{AI_GROUP_NAME} = url-test,policy-regex-filter={AI_GROUP_FILTER},interval=600,timeout=5,tolerance=60,url=http://www.gstatic.com/generate_204
"""


def log(msg: str) -> None:
    print(msg, flush=True)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def resolve_release_tag(repo: str) -> str:
    """不跟随重定向，从 releases/latest 的 Location 里取 tag。"""
    url = f"https://github.com/{repo}/releases/latest"
    opener = urllib.request.build_opener(_NoRedirect)
    req = urllib.request.Request(url, headers={"User-Agent": "proxy-rules-builder"})
    try:
        opener.open(req, timeout=60)
    except urllib.error.HTTPError as err:
        if err.code in (301, 302, 303, 307, 308):
            loc = err.headers.get("Location", "")
            if "/releases/tag/" in loc:
                return loc.rstrip("/").rsplit("/", 1)[-1]
    return "latest"


def fetch(url: str, dest: Path) -> None:
    """下载 url 到 dest。"""
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "proxy-rules-builder"})
    with urllib.request.urlopen(req, timeout=300) as resp, open(dest, "wb") as f:
        shutil.copyfileobj(resp, f)


def get_data(url: str, filename: str, repo: str) -> tuple[Path, str]:
    """取回数据文件（按上游 tag 缓存）；下载失败时回退到本地缓存。返回 (路径, 上游 tag)。"""
    dest = CACHE_DIR / filename
    tag = resolve_release_tag(repo)
    tag_file = CACHE_DIR / f"{filename}.tag"
    if dest.exists() and tag_file.exists() and tag_file.read_text(encoding="utf-8").strip() == tag:
        return dest, tag
    try:
        fetch(url, dest)
        tag_file.write_text(tag + "\n", encoding="utf-8", newline="\n")
        return dest, tag
    except Exception as exc:  # noqa: BLE001
        if dest.exists():
            log(f"[warn] 下载失败，使用本地缓存 {filename}: {exc}")
            cached_tag = tag_file.read_text(encoding="utf-8").strip() if tag_file.exists() else "cache"
            return dest, cached_tag
        raise


def find_v2dat(explicit: str | None) -> str:
    if explicit:
        p = Path(explicit)
        if p.is_file():
            return str(p)
        raise SystemExit(f"找不到 v2dat: {explicit}")
    found = shutil.which("v2dat")
    if not found:
        raise SystemExit("找不到 v2dat，请用 --v2dat 指定路径，或把 v2dat 加入 PATH")
    return found


def run_v2dat(v2dat: str, kind: str, filters: list[str], data_file: Path, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [v2dat, "unpack", kind, "-o", str(out_dir)]
    for f in filters:
        cmd += ["-f", f]
    cmd.append(str(data_file))
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise SystemExit(f"v2dat 执行失败:\n{proc.stdout}\n{proc.stderr}")


def parse_geosite(txt: Path) -> tuple[list[tuple[str, str]], list[str]]:
    """解析 v2dat 导出的 geosite 文本，返回 (规则列表, 被丢弃的 regexp 列表)。"""
    rules: list[tuple[str, str]] = []
    regexps: list[str] = []
    seen: set[tuple[str, str]] = set()
    for raw in txt.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("regexp:"):
            regexps.append(line[len("regexp:"):])
            continue
        if line.startswith("keyword:"):
            rule = ("DOMAIN-KEYWORD", line[len("keyword:"):])
        elif line.startswith("full:"):
            rule = ("DOMAIN", line[len("full:"):])
        elif ":" in line:
            raise SystemExit(f"未知条目格式: {line!r}")
        else:
            rule = ("DOMAIN-SUFFIX", line)
        rtype, value = rule
        if not VALID_VALUE.match(value):
            raise SystemExit(f"域名值含非法字符，上游数据格式可能变了: {value!r}")
        if rule in seen:
            continue
        seen.add(rule)
        rules.append(rule)
    return rules, regexps


def parse_geoip(txt: Path) -> list[tuple[str, str]]:
    rules: list[tuple[str, str]] = []
    for raw in txt.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        rtype = "IP-CIDR6" if ":" in line else "IP-CIDR"
        rules.append((rtype, line))
    return rules


def parse_custom_list(path: Path) -> list[tuple[str, str]]:
    """读取手工维护的规则集（每行 TYPE,VALUE，注释与空行忽略）。"""
    rules: list[tuple[str, str]] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(",")
        if len(parts) != 2 or parts[0] not in ("DOMAIN", "DOMAIN-SUFFIX"):
            raise SystemExit(f"{path.name} 有无法识别的规则行: {line}")
        rules.append((parts[0], parts[1]))
    return rules


def render_list(tag: str, name: str, rules: list[tuple[str, str]]) -> str:
    lines = [
        f"# NAME: {name}",
        f"# SOURCE: geosite:{tag} @ v2fly/domain-list-community dlc.dat (v2dat 导出)",
        f"# TOTAL: {len(rules)}",
    ]
    lines += [f"{rtype},{value}" for rtype, value in rules]
    return "\n".join(lines) + "\n"


def render_ip_list(rules: list[tuple[str, str]]) -> str:
    lines = [
        "# NAME: private-ip",
        "# SOURCE: geoip:private @ v2fly/geoip geoip.dat (v2dat 导出)",
        f"# TOTAL: {len(rules)}",
    ]
    lines += [f"{rtype},{cidr},no-resolve" for rtype, cidr in rules]
    return "\n".join(lines) + "\n"


def geoip_lines(rules: list[tuple[str, str]], policy: str) -> list[str]:
    return [f"{rtype},{cidr},{policy},no-resolve" for rtype, cidr in rules]


def render_conf_remote(
    geoip_rules: list[tuple[str, str]],
    stats: dict[str, int],
    regexps: list[str],
    custom_counts: dict[str, int],
) -> str:
    no = iter(CIRCLED)
    L: list[str] = [GENERAL.rstrip(), "", PROXY_GROUP.rstrip(), "", "[Rule]"]
    L += [
        f"# {next(no)} 阻断 UDP/443（QUIC） ← Xray: port=443 network=udp → block",
        "AND,((PROTOCOL,UDP),(DST-PORT,443)),REJECT",
        "",
        f"# {next(no)} geosite:private → direct（内网域名直连，{stats['private']} 条）",
        f"RULE-SET,{RAW_BASE}/shadowrocket/rules/private.list,DIRECT",
        "",
        f"# {next(no)} geoip:private → direct（内网 IP 直连，{len(geoip_rules)} 段）",
        f"RULE-SET,{RAW_BASE}/shadowrocket/rules/private-ip.list,DIRECT",
        "",
        f"# {next(no)} geosite:category-ads-all → block（广告拦截，{stats['ads']} 条）",
        "#   ⚠ 拦截必须排在 cn.list 之前：cn.list 含 zijieapi.com / qznovelvod.com 等宽后缀，",
        "#   排在它后面会被先匹配成 DIRECT 放行。",
        f"RULE-SET,{RAW_BASE}/shadowrocket/rules/ads.list,REJECT",
        "",
    ]
    for name, title, _src in CUSTOM_LISTS:
        L += [
            f"# {next(no)} {title}（手工维护，{custom_counts[name]} 条）",
            f"RULE-SET,{RAW_BASE}/shadowrocket/rules/{name}.list,REJECT",
            "",
        ]
    L += [
        f"# {next(no)} geosite:cn → direct（国内域名直连，{stats['cn']} 条）",
        f"RULE-SET,{RAW_BASE}/shadowrocket/rules/cn.list,DIRECT",
        "",
        f"# {next(no)} geoip:cn → direct（Shadowrocket 内置 GeoIP 库；no-resolve：域名不解析后套 GEOIP，与原 Xray 默认 AsIs 一致）",
        "GEOIP,CN,DIRECT,no-resolve",
        "",
        f"# {next(no)} geosite:category-ai-!cn → 原出站 4726490586660054919-proxy-de-admin，此处走 {AI_GROUP_NAME}（{stats['ai']} 条）",
        f"RULE-SET,{RAW_BASE}/shadowrocket/rules/ai.list,{AI_GROUP_NAME}",
        "",
        f"# {next(no)} port 0-65535 → proxy（兜底）→ {PROXY_GROUP_NAME}（url-test 自动选延迟最低的节点）",
        f"FINAL,{PROXY_GROUP_NAME}",
        "",
        "# —— 与原 Xray 配置的差异 ——",
        "# · 原规则末尾两条 inboundTag 分流（direct-dns-1/2 → direct、dns-module → proxy）属于 Xray 内置 DNS 模块，",
        "#   Shadowrocket 无 inboundTag 概念，DNS 分流由 [General] 的 dns-server / fallback-dns-server 承担，未生成规则。",
        f"# · geosite 中的 regexp 条目（共 {len(regexps)} 条）Shadowrocket 不支持，已丢弃：",
    ]
    L += [f"#   - {r}" for r in regexps]
    return "\n".join(L) + "\n"


def render_conf_inline(
    geosite_rules: dict[str, list[tuple[str, str]]],
    geoip_rules: list[tuple[str, str]],
    regexps: list[str],
    custom_rules: dict[str, list[tuple[str, str]]],
) -> str:
    no = iter(CIRCLED)
    L: list[str] = [GENERAL.rstrip(), "", PROXY_GROUP.rstrip(), "", "[Rule]"]
    L += [
        f"# {next(no)} 阻断 UDP/443（QUIC） ← Xray: port=443 network=udp → block",
        "AND,((PROTOCOL,UDP),(DST-PORT,443)),REJECT",
        "",
        f"# {next(no)} geosite:private → direct（内网域名直连，{len(geosite_rules['private'])} 条）",
    ]
    L += [f"{rtype},{value},DIRECT" for rtype, value in geosite_rules["private"]]
    L += ["", f"# {next(no)} geoip:private → direct（内网 IP 直连，{len(geoip_rules)} 段）"]
    L += geoip_lines(geoip_rules, "DIRECT")
    L += [
        "",
        f"# {next(no)} geosite:category-ads-all → block（广告拦截，{len(geosite_rules['ads'])} 条）",
        "#   ⚠ 拦截必须排在 cn 之前：cn 含 zijieapi.com / qznovelvod.com 等宽后缀，排在后面会被先匹配成 DIRECT 放行。",
    ]
    L += [f"{rtype},{value},REJECT" for rtype, value in geosite_rules["ads"]]
    for name, title, _src in CUSTOM_LISTS:
        rules = custom_rules[name]
        L += ["", f"# {next(no)} {title}（手工维护，{len(rules)} 条）"]
        L += [f"{rtype},{value},REJECT" for rtype, value in rules]
    L += ["", f"# {next(no)} geosite:cn → direct（国内域名直连，{len(geosite_rules['cn'])} 条）"]
    L += [f"{rtype},{value},DIRECT" for rtype, value in geosite_rules["cn"]]
    L += [
        "",
        f"# {next(no)} geoip:cn → direct（Shadowrocket 内置 GeoIP 库；no-resolve：域名不解析后套 GEOIP，与原 Xray 默认 AsIs 一致）",
        "GEOIP,CN,DIRECT,no-resolve",
        "",
        f"# {next(no)} geosite:category-ai-!cn → 原出站 4726490586660054919-proxy-de-admin，此处走 {AI_GROUP_NAME}（{len(geosite_rules['ai'])} 条）",
    ]
    L += [f"{rtype},{value},{AI_GROUP_NAME}" for rtype, value in geosite_rules["ai"]]
    L += [
        "",
        f"# {next(no)} port 0-65535 → proxy（兜底）→ {PROXY_GROUP_NAME}（url-test 自动选延迟最低的节点）",
        f"FINAL,{PROXY_GROUP_NAME}",
        "",
        "# —— 与原 Xray 配置的差异 ——",
        "# · 原规则末尾两条 inboundTag 分流（direct-dns-1/2 → direct、dns-module → proxy）属于 Xray 内置 DNS 模块，",
        "#   Shadowrocket 无 inboundTag 概念，DNS 分流由 [General] 的 dns-server / fallback-dns-server 承担，未生成规则。",
        f"# · geosite 中的 regexp 条目（共 {len(regexps)} 条）Shadowrocket 不支持，已丢弃：",
    ]
    L += [f"#   - {r}" for r in regexps]
    return "\n".join(L) + "\n"


def render_stats(
    stats: dict[str, int],
    geoip_count: int,
    regexps: list[str],
    geosite_tag: str,
    geoip_tag: str,
    custom_counts: dict[str, int],
) -> str:
    rows = [
        ("private.list", "geosite:private", stats["private"], "DIRECT"),
        ("private-ip.list", "geoip:private", geoip_count, "DIRECT"),
        ("cn.list", "geosite:cn", stats["cn"], "DIRECT"),
        ("ads.list", "geosite:category-ads-all", stats["ads"], "REJECT"),
    ]
    rows += [(f"{name}.list", src, custom_counts[name], "REJECT") for name, _title, src in CUSTOM_LISTS]
    rows += [("ai.list", "geosite:category-ai-!cn", stats["ai"], AI_GROUP_NAME)]
    L = [
        "| 规则集 | 来源标签 | 条目数 | 策略 |",
        "|---|---|---:|---|",
    ]
    L += [f"| `{f}` | `{src}` | {n} | `{pol}` |" for f, src, n, pol in rows]
    L += [
        "| 内置 `GEOIP,CN,DIRECT,no-resolve` | `geoip:cn` | — | `DIRECT` |",
        "",
        f"- 上游数据：`v2fly/domain-list-community` `dlc.dat` @ `{geosite_tag}`；`v2fly/geoip` `geoip.dat` @ `{geoip_tag}`",
        f"- 被丢弃的 regexp 条目：{len(regexps)} 条（Shadowrocket 不支持正则域名规则）",
    ]
    return "\n".join(L)


def bump_version_and_changelog(geosite_tag: str, geoip_tag: str) -> None:
    """递增 patch 版本号并在 README 的 Changelog 区块顶部插入记录。"""
    version = VERSION_FILE.read_text(encoding="utf-8").strip()
    major, minor, patch = (int(x) for x in version.split("."))
    new_version = f"{major}.{minor}.{patch + 1}"
    VERSION_FILE.write_text(new_version + "\n", encoding="utf-8", newline="\n")

    today = datetime.now(CST).strftime("%Y-%m-%d")
    entry = (
        f"- **v{new_version}**（{today}）：跟随上游更新规则"
        f"（geosite `{geosite_tag}` / geoip `{geoip_tag}`）。\n"
    )
    readme = README_FILE.read_text(encoding="utf-8")
    marker = "<!-- CHANGELOG:START -->\n"
    if marker not in readme:
        raise SystemExit("README.md 缺少 CHANGELOG:START 标记")
    readme = readme.replace(marker, marker + entry, 1)
    README_FILE.write_text(readme, encoding="utf-8", newline="\n")
    log(f"版本已递增: v{version} -> v{new_version}")


def write_if_changed(path: Path, content: str) -> bool:
    old = path.read_text(encoding="utf-8") if path.exists() else None
    if old == content:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description="生成 Shadowrocket 规则")
    parser.add_argument("--v2dat", help="v2dat 可执行文件路径（默认从 PATH 查找）")
    parser.add_argument("--bump", action="store_true", help="规则有变化时递增版本并写 Changelog")
    args = parser.parse_args()

    v2dat = find_v2dat(args.v2dat)

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    geoip_file, geoip_tag = get_data(GEOIP_URL, "geoip.dat", "v2fly/geoip")
    geosite_file, geosite_tag = get_data(GEOSITE_URL, "dlc.dat", "v2fly/domain-list-community")
    log(f"数据就绪: geosite @ {geosite_tag}, geoip @ {geoip_tag}")

    work = CACHE_DIR / "unpacked"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)

    run_v2dat(v2dat, "geosite", [t for t, _, _ in GEOSITE_TAGS], geosite_file, work)
    run_v2dat(v2dat, "geoip", ["private"], geoip_file, work)

    geosite_rules: dict[str, list[tuple[str, str]]] = {}
    all_regexps: list[str] = []
    for tag, name, _policy in GEOSITE_TAGS:
        txt = work / f"{geosite_file.stem}_{tag}.txt"
        if not txt.exists():
            raise SystemExit(f"v2dat 没有产出 {txt.name}")
        rules, regexps = parse_geosite(txt)
        geosite_rules[name] = rules
        all_regexps += [f"{tag}: {r}" for r in regexps]

    geoip_txt = work / f"{geoip_file.stem}_private.txt"
    geoip_rules = parse_geoip(geoip_txt)

    stats = {name: len(rules) for name, rules in geosite_rules.items()}
    custom_rules = {name: parse_custom_list(RULES_DIR / f"{name}.list") for name, _, _ in CUSTOM_LISTS}
    custom_counts = {name: len(rules) for name, rules in custom_rules.items()}

    contents: dict[Path, str] = {}
    for tag, name, _policy in GEOSITE_TAGS:
        contents[RULES_DIR / f"{name}.list"] = render_list(tag, name, geosite_rules[name])
    contents[RULES_DIR / "private-ip.list"] = render_ip_list(geoip_rules)
    contents[CONF_REMOTE] = render_conf_remote(geoip_rules, stats, all_regexps, custom_counts)
    contents[CONF_INLINE] = render_conf_inline(geosite_rules, geoip_rules, all_regexps, custom_rules)

    stats_text = render_stats(
        stats, len(geoip_rules), all_regexps, geosite_tag, geoip_tag, custom_counts
    )

    changed = sum(
        1
        for path, content in contents.items()
        if not path.exists() or path.read_text(encoding="utf-8") != content
    )

    if changed == 0:
        log("规则无变化，未写入任何文件")
        return

    for path, content in contents.items():
        write_if_changed(path, content)

    if args.bump:
        bump_version_and_changelog(geosite_tag, geoip_tag)

    # 刷新 README 的 STATS 区块
    if README_FILE.exists():
        readme = README_FILE.read_text(encoding="utf-8")
        start, end = "<!-- STATS:START -->", "<!-- STATS:END -->"
        if start in readme and end in readme:
            pre, rest = readme.split(start, 1)
            _, post = rest.split(end, 1)
            readme = pre + start + "\n" + stats_text + "\n" + end + post
            write_if_changed(README_FILE, readme)

    log("生成完成：")
    for name in ("private", "cn", "ads", "ai"):
        log(f"  {name}.list: {stats[name]} 条")
    log(f"  private-ip.list: {len(geoip_rules)} 段")
    for name, _title, _src in CUSTOM_LISTS:
        log(f"  {name}.list: {custom_counts[name]} 条（手工维护）")
    log(f"  丢弃 regexp: {len(all_regexps)} 条")
    log(f"  变化文件数: {changed}")


if __name__ == "__main__":
    main()
