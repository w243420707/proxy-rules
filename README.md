# proxy-rules

把一段 Xray 路由规则（使用 `geosite:` / `geoip:` 标签）转换为 **Shadowrocket 可直接使用的规则**。

思路：Shadowrocket 原生不支持 `geosite:xxx` 标签语法。先用 `v2dat` 把 [v2fly/domain-list-community](https://github.com/v2fly/domain-list-community) 的 `geosite` 标签解包成纯域名列表，再转成 Shadowrocket 规则集与配置文件，功能等价。

原始 Xray 规则原样保存在 [`v2rayn.json`](v2rayn.json)；给 v2rayN 用的有两份：带中文别名的 [`v2rayn-rules.json`](v2rayn-rules.json)（路由设置 → 导入规则），和包好 `routing` 可直接粘贴的 [`v2rayn-custom.json`](v2rayn-custom.json)（自定义配置）。

## 直接用的链接

| 客户端 | 用哪个 | 链接 |
|---|---|---|
| **Shadowrocket**（推荐） | 主配置，远程引用规则集，上游更新自动生效 | `https://raw.githubusercontent.com/w243420707/proxy-rules/main/shadowrocket/shadowrocket.conf` |
| Shadowrocket（离线兜底） | 全量内联配置，下载后用 App 打开导入 | `https://raw.githubusercontent.com/w243420707/proxy-rules/main/shadowrocket/shadowrocket-inline.conf` |
| **v2rayN**（推荐） | 路由规则数组，带别名（路由设置 → 导入规则 → 从剪贴板） | `https://raw.githubusercontent.com/w243420707/proxy-rules/main/v2rayn-rules.json` |
| v2rayN（自定义配置） | `{"routing":{"rules":[…]}}`，整段粘贴到高级功能 | `https://raw.githubusercontent.com/w243420707/proxy-rules/main/v2rayn-custom.json` |
| v2rayN（原样存档） | 原始 rules 数组，无别名，不直接粘 | `https://raw.githubusercontent.com/w243420707/proxy-rules/main/v2rayn.json` |

- 仓库国内访问不稳时，把上表链接里 `https://raw.githubusercontent.com/w243420707/proxy-rules/main/` 换成 `https://cdn.jsdelivr.net/gh/w243420707/proxy-rules@main/`（CDN 缓存可能有延迟）。
- 怎么用：
  - **Shadowrocket**：配置 → 添加配置 → 从 URL 下载 → 粘贴主配置链接 → 使用配置（节点需在 App 里自行添加/订阅，配置不含节点）。
  - **v2rayN**：浏览器打开 `v2rayn-rules.json` 链接 → 全选复制 → v2rayN「路由设置 → 导入规则 → 从剪贴板」→ 选「替换」或「追加」。带中文别名，出站用 v2rayN 内置的 `proxy` / `direct` / `block`。依赖 v2rayN 自带的 `geosite.dat` / `geoip.dat`，在路由设置里更新一次 geo 文件即可。（也可以走「路由设置 → 高级功能 → 自定义配置」，粘贴 `v2rayn-custom.json` 整段；这种方式规则不在界面里显示、没有别名。）

## 文件说明

| 路径 | 说明 |
|---|---|
| `v2rayn.json` | 原始 Xray / V2RayN 路由规则数组（原样保存） |
| `v2rayn-rules.json` | v2rayN 路由设置可直接导入的规则数组（补了中文别名 `remarks`、`enabled`，出站统一为内置 `proxy`/`direct`/`block`） |
| `v2rayn-custom.json` | 同一份规则包上 `{"routing":{"rules":[…]}}`，可直接粘贴进 v2rayN 自定义配置 |
| `shadowrocket/shadowrocket.conf` | **主配置（推荐）**：`[General]` + `[Proxy Group]` + `[Rule]`，规则集用 `RULE-SET` 远程引用本仓库 `rules/*.list` |
| `shadowrocket/shadowrocket-inline.conf` | **全量内联版**：所有域名直接写进 `[Rule]`，不依赖 GitHub raw，导入即用 |
| `shadowrocket/rules/private.list` | `geosite:private` → `DOMAIN-SUFFIX` / `DOMAIN` |
| `shadowrocket/rules/private-ip.list` | `geoip:private` → 18 条 `IP-CIDR` / `IP-CIDR6`（带 `no-resolve`） |
| `shadowrocket/rules/cn.list` | `geosite:cn` → `DOMAIN-SUFFIX` / `DOMAIN` |
| `shadowrocket/rules/ads.list` | `geosite:category-ads-all` → `DOMAIN-SUFFIX` / `DOMAIN` |
| `shadowrocket/rules/hongguo.list` | 红果短剧精准去广告（56 条精确域名，手工维护：穿山甲广告 API / 素材签名 / 插播广告视频 / 埋点） |
| `shadowrocket/rules/fanqie.list` | 番茄小说精准去广告（67 条精确域名，手工维护：穿山甲广告联盟 / 广告计费调度 / 素材签名 / 插播广告视频 / 埋点） |
| `shadowrocket/rules/ai.list` | `geosite:category-ai-!cn` → `DOMAIN-SUFFIX` / `DOMAIN` |
| `scripts/build.py` | 生成脚本：下载最新数据 → v2dat 解包 → 生成规则 |
| `.github/workflows/update.yml` | 每天自动跟随上游更新规则并递增版本 |
| `html/` | 计划结构图与验收清单 |

## 规则映射（拦截段已提前到 `cn` 之前）

> 为什么拦截要排在 `cn.list` 前面：`cn.list` 来自 `geosite:cn`，里面含 `zijieapi.com`、`qznovelvod.com`、`snssdk.com` 等宽后缀。Shadowrocket 自上而下命中即停，若广告拦截排在 `cn.list` 之后，红果清单 56 条里有 50 条、`ads.list` 916 条里有 449 条会先被 `cn` 匹配成 DIRECT 放行。因此实际顺序为：私有直连 → 广告拦截（ads → 红果 → 番茄）→ 国内直连 → AI → 兜底。

| # | 原 Xray 规则 | Shadowrocket 规则 |
|---|---|---|
| 1 | `port=443, network=udp` → `block` | `AND,((PROTOCOL,UDP),(DST-PORT,443)),REJECT` |
| 2 | `geosite:private` → `direct` | `RULE-SET,…/private.list,DIRECT` |
| 3 | `geoip:private` → `direct` | `RULE-SET,…/private-ip.list,DIRECT`（18 条 `IP-CIDR` / `IP-CIDR6`，均带 `no-resolve`） |
| 4 | `geosite:category-ads-all` → `block` | `RULE-SET,…/ads.list,REJECT`（提前到 `cn` 之前，否则约一半被 `cn` 抢先放行） |
| 5 | （新增，非原 Xray 规则）红果短剧去广告 | `RULE-SET,…/hongguo.list,REJECT`（56 条精确域名，手工维护，同样排在 `cn` 之前） |
| 6 | （新增，非原 Xray 规则）番茄小说去广告 | `RULE-SET,…/fanqie.list,REJECT`（67 条精确域名，手工维护，排在 `cn` 之前） |
| 7 | `geosite:cn` → `direct` | `RULE-SET,…/cn.list,DIRECT` |
| 8 | `geoip:cn` → `direct` | `GEOIP,CN,DIRECT,no-resolve`（Shadowrocket 内置 GeoIP 库；域名不解析后套 GEOIP） |
| 9 | `geosite:category-ai-!cn` → `4726490586660054919-proxy-de-admin` | `RULE-SET,…/ai.list,AI分组`（`url-test`，按关键词筛节点后自动选延迟最低） |
| 10 | `port=0-65535` → `proxy` | `FINAL,日常代理`（`[Proxy Group]` 里的 `url-test` 分组，自动选延迟最低的节点） |
| — | `inboundTag=direct-dns-1/2` → `direct` | 无对应，由 `[General] dns-server` 承担 |
| — | `inboundTag=dns-module` → `proxy` | 无对应，由 `[General] dns-server` / `fallback-dns-server` 承担 |

类型转换：

- `geosite` 的 `domain:example.com`（v2dat 输出无前缀） → `DOMAIN-SUFFIX,example.com`
- `geosite` 的 `full:example.com` → `DOMAIN,example.com`
- `geosite` 的 `keyword:xxx` → `DOMAIN-KEYWORD,xxx`
- `geosite` 的 `regexp:xxx` → **丢弃**（Shadowrocket 规则不支持正则域名），清单见配置末尾注释
- `geoip:private` 的 CIDR → `IP-CIDR`（IPv4）/ `IP-CIDR6`（IPv6），统一加 `no-resolve`

## 使用方法

配置文件**不含节点**，先在 Shadowrocket 首页添加自己的节点或订阅。

两份配置都带两个代理分组：

```ini
[Proxy Group]
日常代理 = url-test,policy-regex-filter=(?i)(?=.*(美国|新加坡|英国|德国|(?<![a-z])de(?![a-z])|(?<![a-z])us(?![a-z])|admin))^((?!(剩余|到期|流量|套餐|官网|重置|expire|traffic)).)*$,interval=600,timeout=5,tolerance=50,url=http://www.gstatic.com/generate_204
AI分组 = url-test,policy-regex-filter=(?i)(美国|新加坡|英国|德国|(?<![a-z])de(?![a-z])|(?<![a-z])us(?![a-z])),interval=600,timeout=5,tolerance=60,url=http://www.gstatic.com/generate_204
```

- `日常代理`：`url-test`，只收名称命中 `美国`、`新加坡`、`英国`、`德国`、`admin`，或作为独立英文词出现的 `DE` / `US`（忽略大小写，前后不能紧挨其他英文字母）的节点；仍排除名称含「剩余 / 到期 / 流量 / 套餐 / 官网 / 重置 / expire / traffic」的提示节点。每 600 秒通过 `http://www.gstatic.com/generate_204` 测速一次，自动选延迟最低的节点（5 秒超时，切换容忍 50）。`FINAL,日常代理` 让兜底流量走它。
- `AI分组`：`url-test`，只收名称命中 `美国`、`新加坡`、`英国`、`德国`，或作为独立英文词出现的 `DE` / `US`（忽略大小写，前后不能紧挨其他英文字母）的节点；在组内每 600 秒测速一次，自动选延迟最低（切换容忍 60）。第 ⑧ 条 `ai.list` 的 AI 流量走它。
- 两个分组的成员完全由关键词决定，订阅新增或改名后自动重新匹配；如果某个组为空，说明订阅里没有名字命中该组关键词的节点，补关键词即可。
- Shadowrocket 的 `url-test` 分组不能在 App 内手动勾选成员；想手动挑节点，把 `url-test` 换成 `select`，保存后到「代理分组 → 对应分组」里选择。
- 节点很多时测速略耗电，把 `interval` 调大（单位秒）；手动选择可能被重新下载仓库配置覆盖。

### 方式一：主配置 + 远程规则集（推荐，随仓库自动更新）

1. Shadowrocket → 配置 → 添加配置（或右上角 `+` → 从 URL 下载）
2. 填入：`https://raw.githubusercontent.com/w243420707/proxy-rules/main/shadowrocket/shadowrocket.conf`
3. 启用该配置；规则集会在需要时从本仓库 `rules/*.list` 拉取
4. 规则集更新：配置 → 该配置右侧 `i` → 更新规则集

> `rules/*.list` 只含「类型,值」，策略写在主配置 `RULE-SET` 行的末尾。仓库必须保持 public，Shadowrocket 才能拉取 raw 链接。

### 方式二：全量内联版（离线、不依赖远程）

1. 把 `shadowrocket/shadowrocket-inline.conf` 传到手机（AirDrop / 文件 / 任意链接）
2. 用 Shadowrocket 打开该文件，或 配置 → 添加配置 → 从文件导入
3. 启用后即生效；上游数据更新时需重新获取新版文件

### 方式三：只把规则集当普通规则用

任意 Shadowrocket 配置里按需引用，例如：

```ini
[Rule]
RULE-SET,https://raw.githubusercontent.com/w243420707/proxy-rules/main/shadowrocket/rules/ads.list,REJECT
RULE-SET,https://raw.githubusercontent.com/w243420707/proxy-rules/main/shadowrocket/rules/hongguo.list,REJECT
RULE-SET,https://raw.githubusercontent.com/w243420707/proxy-rules/main/shadowrocket/rules/fanqie.list,REJECT
RULE-SET,https://raw.githubusercontent.com/w243420707/proxy-rules/main/shadowrocket/rules/ai.list,PROXY
RULE-SET,https://raw.githubusercontent.com/w243420707/proxy-rules/main/shadowrocket/rules/cn.list,DIRECT
RULE-SET,https://raw.githubusercontent.com/w243420707/proxy-rules/main/shadowrocket/rules/private.list,DIRECT
GEOIP,CN,DIRECT,no-resolve
FINAL,PROXY
```

> 注意：`ads.list` / `hongguo.list` / `fanqie.list` 必须写在 `cn.list` 之前，否则其中大量域名会被 `cn` 先匹配成 DIRECT。

## 与原 Xray 规则的差异

- **红果短剧去广告（新增）**：原 Xray 规则里没有，社区规则库也未收录红果自身广告域名，因此单独新建 `hongguo.list`（56 条精确域名，手工维护，不随上游重建）：合并 `akiralereal/ifansclub-toolkit`、`abclq/home-dns-adblock`、`smithwhere/hongguo-lite` 等来源，覆盖穿山甲广告 API、字节广告接口（`ads3/5-normal-*`）、素材签名域、插播广告视频源（`v*-reading-ad.qznovelvod.com`）与埋点上报。全部为 `DOMAIN`/`DOMAIN-SUFFIX` 精确规则，**不拦** `snssdk.com` / `zijieapi.com` 主域与正片 CDN（`reading-video`）。若出现“看广告得金币/签到”异常，删掉清单第 ④ 段（埋点 13 条）即可；完全不想要就删主配置 ⑤ 那一行。该条与 `ads.list` 都排在 `cn.list` 之前，否则会被 `cn` 的宽后缀抢先直连放行（v1.0.15 修复）。
- **番茄小说去广告（新增）**：`fanqie.list`（67 条精确域名，手工维护）：合并 `abclq/home-dns-adblock`、`honue/rules`、`zqzess`、`aixi134/fanqie-loon-adblock` 等社区来源，覆盖穿山甲 / Pangle 广告联盟（`pangolin-sdk-toutiao.com`、`pglstatp-toutiao.com`、`pglstatp.com`、`pangle.io`、`ad.toutiao.com`）、广告计费与调度（`ads*/ad/minigame*/tnc*.zijieapi.com`、`dig.bdurl.net`）、素材签名（`p*-ad-sign.byteimg.com`）、插播广告视频（`v*-reading-ad.qznovelvod.com`）、埋点（`fqnovel.com` applog、`i/i-lq/mcs/security-lq/vas-lf-x/tnc3-*.snssdk.com`）与随机广告 CDN。**不拦**正文与风控：`reading.snssdk.com`、`is.snssdk.com`（清单内不含；但 `hongguo.list` 第 ④ 段有 `is.snssdk.com` / `is-lq.snssdk.com` 两条会全局生效，如番茄登录或功能异常先删那两条）、`api*-normal-sinfonline*.fqnovel.com`、`fqnovelpic.com` 图床、`*-reading-video` 正片、`qznovelvod.com` / `fqnovelvod.com` / `byteimg.com` / `snssdk.com` 裸域。番茄阅读页插页广告走 `reading.snssdk.com/reading/commerceapi/` 路径，纯域名规则拦不到（需 MITM 路径规则，未做）；本清单清除的是联盟广告、素材签名、插播广告视频、埋点与广告位调度。如异常可整段删注释标明的分段，或删主配置 ⑥ 那一行。
- **inboundTag 两条**：是 Xray 内置 DNS 模块的分流（`direct-dns-1/2` 直连解析、`dns-module` 走代理解析）。Shadowrocket 没有入站标签概念，DNS 行为由 `[General]` 的 `dns-server`（国内 DoH 直连解析）与 `fallback-dns-server` 控制，因此不生成对应规则。
- **regexp 条目**：Shadowrocket 不支持正则域名规则，全部丢弃，条数和内容写在生成配置的末尾注释里。
- **`4726490586660054919-proxy-de-admin`**：原规则里是特定出站，这里映射为 `AI分组`（`url-test`，只收名称命中 `美国 / 新加坡 / 英国 / 德国 / DE / US` 的节点，组内自动选延迟最低）。改关键词就改 `[Proxy Group]` 里 `AI分组` 那行的 `policy-regex-filter`。
- **兜底出站**：原 `proxy` 映射为 `[Proxy Group]` 的 `日常代理`（`url-test` 自动选延迟最低）
- **geoip:cn**：使用 Shadowrocket 内置 GeoIP 库（`GEOIP,CN,DIRECT,no-resolve`），不展开成 CIDR 列表。带 `no-resolve` 是为了域名连接不被本地解析结果误判：原 Xray 未设 `domainStrategy`（默认 AsIs），域名不会先解析再套 `geoip:cn`；不加的话国内 DoH 解析 GitHub 等海外域名时，解析结果可能被判成 CN 而直连。
- `bypass-system`、`skip-proxy`、`tun-excluded-routes`、DNS 等 `[General]` 项是通用默认值，可按自己习惯调整。

## 数据更新

- `geosite` 数据跟随 [`v2fly/domain-list-community`](https://github.com/v2fly/domain-list-community) 的 `dlc.dat` 更新；`geoip` 跟随 [`v2fly/geoip`](https://github.com/v2fly/geoip) 更新。
- `shadowrocket/rules/hongguo.list`、`shadowrocket/rules/fanqie.list` 是手工维护清单，生成脚本只读取不覆盖，上游更新不会改动它们。
- `.github/workflows/update.yml` 每天检查一次：重新下载最新数据、用 v2dat 解包、重新生成规则；**仅当规则内容变化时**才递增 `VERSION` 的 patch 号、写入下方 Changelog 并提交。
- 也可手动触发：Actions → Update rules → Run workflow。

## 本地生成

需要 Python 3.9+ 与 [v2dat](https://github.com/urlesistiana/v2dat)（`go install github.com/urlesistiana/v2dat@latest`）。

```bash
python scripts/build.py --v2dat /path/to/v2dat          # 重新生成规则
python scripts/build.py --v2dat /path/to/v2dat --bump   # 有变化时同时递增版本与 Changelog
```

## 统计

<!-- STATS:START -->
| 规则集 | 来源标签 | 条目数 | 策略 |
|---|---|---:|---|
| `private.list` | `geosite:private` | 132 | `DIRECT` |
| `private-ip.list` | `geoip:private` | 18 | `DIRECT` |
| `cn.list` | `geosite:cn` | 6987 | `DIRECT` |
| `ads.list` | `geosite:category-ads-all` | 905 | `REJECT` |
| `hongguo.list` | `手工维护（红果短剧）` | 56 | `REJECT` |
| `fanqie.list` | `手工维护（番茄小说）` | 67 | `REJECT` |
| `ai.list` | `geosite:category-ai-!cn` | 257 | `AI分组` |
| 内置 `GEOIP,CN,DIRECT,no-resolve` | `geoip:cn` | — | `DIRECT` |

- 上游数据：`v2fly/domain-list-community` `dlc.dat` @ `20261231063245`；`v2fly/geoip` `geoip.dat` @ `202612300344`
- 被丢弃的 regexp 条目：6 条（Shadowrocket 不支持正则域名规则）
<!-- STATS:END -->

## 更新日志 (Changelog)

<!-- CHANGELOG:START -->
- **v1.0.20**（2027-01-02）：新增番茄小说去广告清单 `shadowrocket/rules/fanqie.list`（67 条精确域名，手工维护，合并 abclq/home-dns-adblock、honue/rules、zqzess、aixi134 等社区来源）：穿山甲/Pangle 广告联盟 6 条、广告计费与调度（ads*/minigame*/tnc*.zijieapi.com、dig.bdurl.net）19 条、素材签名与弹窗 7 条、插播广告视频 9 条、fqnovel 埋点 10 条、snssdk 上报 7 条、随机广告 CDN 9 条；不拦正文与风控（reading.snssdk.com、is.snssdk.com、sinfonline、图床/正片/裸域），番茄阅读页插页广告需 MITM 路径规则、纯域名拦不到。主配置在红果后新增 ⑥ `RULE-SET,…/fanqie.list,REJECT`，后续编号顺延（cn→⑦、GEOIP→⑧、AI→⑨、FINAL→⑩），内联版同步展开；`build.py` 把两个手工清单统一成 `CUSTOM_LISTS` 循环；规则页 9 行 → 10 行。
- **v1.0.19**（2027-01-01）：跟随上游更新规则（geosite `20261231063245` / geoip `202612300344`）。
- **v1.0.18**（2026-12-31）：跟随上游更新规则（geosite `20261230135531` / geoip `202612300344`）。
- **v1.0.17**（2026-12-30）：跟随上游更新规则（geosite `20261229083857` / geoip `202612050636`）。
- **v1.0.16**（2026-12-29）：跟随上游更新规则（geosite `20261229021930` / geoip `202612050636`）。
- **v1.0.15**（2026-12-27）：修复拦截规则被 `cn.list` 抢先放行的顺序问题：`ads.list` 与 `hongguo.list` 从 `cn.list` 之后提前到之前（新顺序 ① UDP/443 → ② private → ③ private-ip → ④ ads → ⑤ 红果 → ⑥ cn → ⑦ GEOIP,CN → ⑧ ai → ⑨ FINAL）。此前 `cn.list` 含 `zijieapi.com` / `qznovelvod.com` / `snssdk.com` 等宽后缀，自上而下命中即停，导致红果 56 条中 50 条、`ads.list` 916 条中 449 条先被匹配为 DIRECT 放行（红果规则实际仅 6 条生效）。主配置、内联版、验收清单同步更新；规则集内容未变。
- **v1.0.14**（2026-12-27）：新增 `shadowrocket/rules/hongguo.list`（56 条精确域名，手工维护，合并 ifansclub-toolkit / abclq/home-dns-adblock / hongguo-lite 等社区来源）精准拦截红果短剧广告：穿山甲广告 API 29 条、素材与落地页 5 条、插播广告视频源 9 条、埋点上报 13 条；主配置在 `ads.list` 后新增 `⑦ RULE-SET,…/hongguo.list,REJECT`，后续编号顺延（AI→⑧、FINAL→⑨），内联版同步展开；规则页 8 行 → 9 行。
- **v1.0.13**（2026-12-26）：跟随上游更新规则（geosite `20261225104325` / geoip `202612050636`）。
- **v1.0.12**（2026-12-25）：跟随上游更新规则（geosite `20261224144619` / geoip `202612050636`）。
- **v1.0.11**（2026-12-21）：跟随上游更新规则（geosite `20261220104844` / geoip `202612050636`）。
- **v1.0.10**（2026-12-20）：跟随上游更新规则（geosite `20261219053929` / geoip `202612050636`）。
- **v1.0.9**（2026-12-17）：跟随上游更新规则（geosite `20261216140025` / geoip `202612050636`）。
- **v1.0.8**（2026-12-16）：跟随上游更新规则（geosite `20261216034132` / geoip `202612050636`）。
- **v1.0.7**（2026-12-15）：「日常代理」由“除提示节点外全部节点”改为按关键词筛选：名称含 美国 / 新加坡 / 英国 / 德国 / admin，或独立英文词 DE / US（忽略大小写，前后非英文字母），仍排除 剩余/到期/流量 等提示节点；AI分组与所有分流规则、测速参数不变。
- **v1.0.6**（2026-12-15）：新增 `[Proxy Group]`「AI分组」（`url-test`，`policy-regex-filter` 只收名称含 美国/新加坡/英国/德国 或独立英文词 DE/US 的节点，组内每 600 秒测速自动选延迟最低）；第 ⑦ 条 `ai.list` 策略由 `PROXY` 改为 `AI分组`，主配置与内联版同步生成，其余规则与「日常代理」不变。
- **v1.0.5**（2026-12-15）：新增 `[Proxy Group]` 代理分组「日常代理」（`url-test`，正则排除信息节点，每 600 秒测速自动选延迟最低），主配置与内联版兜底规则由 `FINAL,PROXY` 改为 `FINAL,日常代理`；AI 那条仍走 `PROXY` 不变。`build.py` 同步生成分组，README 补分组说明与调整方法。
- **v1.0.4**（2026-12-15）：`geoip:private` 的 18 条 `IP-CIDR`/`IP-CIDR6` 从主配置内联挪到独立规则集 `shadowrocket/rules/private-ip.list`，主配置改为 `RULE-SET,…/private-ip.list,DIRECT` 引用；规则行为不变，Shadowrocket 规则页从 25 行收成 8 行（每个规则集一行，URL 末尾即文件名）。`shadowrocket-inline.conf` 保持全量内联不变。
- **v1.0.3**（2026-12-15）：新增 `v2rayn-rules.json`：v2rayN「路由设置 → 导入规则」原生格式，每条规则补上中文别名 `remarks` 与 `enabled`，出站统一为内置 `proxy`/`direct`/`block`（原 `4726490586660054919-proxy-de-admin` 在别的机器上不存在会警告）；README 补 v2rayN 导入步骤。
- **v1.0.2**（2026-12-15）：`GEOIP,CN,DIRECT` 改为 `GEOIP,CN,DIRECT,no-resolve`，避免域名连接被解析结果误判为国内 IP 而直连（如 GitHub 连接显示 DIRECT）；与 Xray 默认 `domainStrategy: AsIs` 语义对齐。
- **v1.0.1**（2026-12-15）：README 顶部新增「直接用的链接」区块，分别给出 Shadowrocket 主配置、内联兜底、jsDelivr 镜像与 v2rayN 自定义配置链接；新增 `v2rayn-custom.json`（包好 `routing` 可直接粘贴到 v2rayN）。
- **v1.0.0**（2026-12-15）：首次发布。用 v2dat 导出 `geosite:private`、`geosite:cn`、`geosite:category-ads-all`、`geosite:category-ai-!cn` 与 `geoip:private`，生成 Shadowrocket 远程规则集主配置与全量内联配置；原 Xray 规则保存为 `v2rayn.json`。
<!-- CHANGELOG:END -->
