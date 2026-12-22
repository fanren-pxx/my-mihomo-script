#!/usr/bin/env python3
"""
基于 AIsouler/MyClash 的 Script/mihomoScript.js 自动应用个人定制补丁。
用法:
  python3 patch_mihomo.py upstream/mihomoScript.js mihomoScript改.js
"""

import re
import sys

# 需要删除的 9 个策略组（对应你在 Bettbox 中关闭的选项）
REMOVED_SERVICES = {
    "Twitter",
    "Reddit",
    "Line",
    "Netflix",
    "PikPak",
    "Spotify",
    "Crypto",
    "PayPal",
    "Patreon",
}

# 分流策略组最终顺序（图一顺序 + 保留的开关启用项）
DESIRED_SERVICE_ORDER = [
    "YouTube",
    "Google",
    "Telegram",
    "GitHub",
    "TikTok",
    "Meta",
    "Gemini",
    "Grok",
    "Claude",
    "GPT",
    "Manus",
    "FCM",
    "Microsoft",
    "Apple",
    "Steam",
    "Emby",
    "EHentai",
    "AdBlock",
]


def must_replace(text: str, old: str, new: str, label: str) -> str:
    if old not in text:
        raise RuntimeError(f"上游源码结构可能已变更，未找到锚点: {label}")
    return text.replace(old, new, 1)


def apply_patch(text: str) -> str:
    # 1. ruleOptionsEnable：拆分 AI -> 5 个独立组、开启韩国与 QUIC 拦截、删除 9 个不用组、按图一顺序排列
    old_opts_pattern = re.compile(
        r"(  // 以下为分流策略配置\n)(.*?)(  // 地区策略组\n)",
        re.S,
    )
    new_opts_body = """  YouTube: true, // YouTube视频平台
  Google: true, // Google服务
  Telegram: true, // Telegram通讯软件
  GitHub: true, // GitHub代码托管平台
  TikTok: true, // TikTok视频平台
  Meta: true, // Meta服务
  Gemini: true, // Google Gemini服务
  Grok: true, // xAI Grok服务
  Claude: true, // Anthropic Claude服务
  GPT: true, // OpenAI GPT服务
  Manus: true, // Manus AI服务
  FCM: true, // GoogleFCM服务
  Microsoft: true, // Microsoft服务
  Apple: true, // Apple服务
  Steam: true, // Steam游戏平台
  Emby: true, // Emby媒体服务
  EHentai: true, // E-Hentai网站
  AdBlock: true, // 广告拦截

"""
    text, count = old_opts_pattern.subn(rf"\1{new_opts_body}\3", text, count=1)
    if count != 1:
        raise RuntimeError("未找到 ruleOptionsEnable 分流策略配置区块")

    text = must_replace(
        text,
        "  韩国: false, // 韩国地区策略组",
        "  韩国: true, // 韩国地区策略组",
        "ruleOptionsEnable.韩国",
    )
    text = must_replace(
        text,
        "  屏蔽代理QUIC流量: false, // 是否屏蔽非国内目标的 QUIC 流量",
        "  屏蔽代理QUIC流量: true, // 是否屏蔽非国内目标的 QUIC 流量",
        "ruleOptionsEnable.屏蔽代理QUIC流量",
    )

    # 2. 调整地区/倍率/家宽策略组顺序（兼容新版 allNodeGroupDefinitions 与旧版 allRegionDefinitions）
    if "const allNodeGroupDefinitions = [...regionDefinitions, ...rateNodeGroupDefinitions, ...homeNodeGroupDefinitions];" in text:
        text = must_replace(
            text,
            "const allNodeGroupDefinitions = [...regionDefinitions, ...rateNodeGroupDefinitions, ...homeNodeGroupDefinitions];",
            """const allNodeGroupDefinitions = [
  ...regionDefinitions.filter((r) => ['香港', '日本', '美国', '新加坡', '台湾'].includes(r.name)),
  rateNodeGroupDefinitions.find((r) => r.name === highRateGroupName),
  regionDefinitions.find((r) => r.name === '韩国'),
  rateNodeGroupDefinitions.find((r) => r.name === lowRateGroupName),
  ...homeNodeGroupDefinitions,
];""",
            "allNodeGroupDefinitions",
        )
    else:
        text = must_replace(
            text,
            "const allRegionDefinitions = [...regionDefinitions, ...rateRegionDefinitions, ...homeRegionDefinitions];",
            """const allRegionDefinitions = [
  ...regionDefinitions.filter((r) => ['香港', '日本', '美国', '新加坡', '台湾'].includes(r.name)),
  rateRegionDefinitions.find((r) => r.name === highRateRegionName),
  regionDefinitions.find((r) => r.name === '韩国'),
  rateRegionDefinitions.find((r) => r.name === lowRateRegionName),
  ...homeRegionDefinitions,
];""",
            "allRegionDefinitions",
        )

    # 3. 修改 Google/Meta 默认地区，拆分 AI -> Gemini/Manus/Grok/GPT/Claude
    text = must_replace(
        text,
        """  {
    name: 'Google',
    baseOption: selectBaseOption,
    providers: {""",
        """  {
    name: 'Google',
    baseOption: selectBaseOption,
    defaultSelected: '日本',
    providers: {""",
        "Google.defaultSelected",
    )
    text = must_replace(
        text,
        """  {
    name: 'Meta',
    baseOption: selectBaseOption,
    providers: {""",
        """  {
    name: 'Meta',
    baseOption: selectBaseOption,
    defaultSelected: '美国',
    providers: {""",
        "Meta.defaultSelected",
    )

    ai_block_pattern = re.compile(
        r"  \{\n    name: 'AI',\n.*?  \},\n",
        re.S,
    )
    split_ai_blocks = """  {
    name: 'Gemini',
    baseOption: selectBaseOption,
    defaultSelected: '日本',
    providers: {
      'google-gemini': {
        ...domainRuleProviderBase,
        url: `${ruleSetBaseUrl}geosite/google-gemini.mrs`,
        path: './ruleset/google-gemini.mrs',
        'path-in-bundle': 'geo/geosite/google-gemini.mrs',
      },
    },
    icon: 'https://fastly.jsdelivr.net/gh/appshubcc/Qure_Style_SVG@main/icon/svg/common/Gemini.svg',
    rules: ['RULE-SET,google-gemini,Gemini'],
  },
  {
    name: 'Manus',
    baseOption: selectBaseOption,
    defaultSelected: '美国',
    providers: {
      manus: {
        ...domainRuleProviderBase,
        url: `${ruleSetBaseUrl}geosite/manus.mrs`,
        path: './ruleset/manus.mrs',
        'path-in-bundle': 'geo/geosite/manus.mrs',
      },
    },
    icon: 'https://fastly.jsdelivr.net/gh/appshubcc/Qure_Style_SVG@main/icon/svg/common/Manus.svg',
    rules: ['RULE-SET,manus,Manus'],
  },
  {
    name: 'Grok',
    baseOption: selectBaseOption,
    defaultSelected: '美国',
    providers: {
      xai: {
        ...domainRuleProviderBase,
        url: `${ruleSetBaseUrl}geosite/xai.mrs`,
        path: './ruleset/xai.mrs',
        'path-in-bundle': 'geo/geosite/xai.mrs',
      },
    },
    icon: 'https://fastly.jsdelivr.net/gh/appshubcc/Qure_Style_SVG@main/icon/svg/common/Grok.svg',
    rules: ['RULE-SET,xai,Grok'],
  },
  {
    name: 'GPT',
    baseOption: selectBaseOption,
    defaultSelected: '美国',
    providers: {
      openai: {
        ...domainRuleProviderBase,
        url: `${ruleSetBaseUrl}geosite/openai.mrs`,
        path: './ruleset/openai.mrs',
        'path-in-bundle': 'geo/geosite/openai.mrs',
      },
      openai_ip: {
        ...ipCidrRuleProviderBase,
        url: `${ruleSetBaseUrl}geoip/openai.mrs`,
        path: './ruleset/openai_ip.mrs',
        'path-in-bundle': 'geo/geoip/openai.mrs',
      },
    },
    icon: `${iconBaseUrl}OpenAI.svg`,
    rules: ['RULE-SET,openai,GPT'],
    ipRules: ['RULE-SET,openai_ip,GPT'],
  },
  {
    name: 'Claude',
    baseOption: selectBaseOption,
    defaultSelected: '美国',
    providers: {
      anthropic: {
        ...domainRuleProviderBase,
        url: `${ruleSetBaseUrl}geosite/anthropic.mrs`,
        path: './ruleset/anthropic.mrs',
        'path-in-bundle': 'geo/geosite/anthropic.mrs',
      },
    },
    icon: 'https://fastly.jsdelivr.net/gh/appshubcc/Qure_Style_SVG@main/icon/svg/common/Claude.svg',
    rules: ['RULE-SET,anthropic,Claude'],
  },
"""
    text, ai_count = ai_block_pattern.subn(split_ai_blocks, text, count=1)
    if ai_count != 1:
        raise RuntimeError("未找到上游 AI 策略组定义块")

    # 4. 重排 serviceConfigs 并删除 9 个关闭组
    start_marker = "const serviceConfigs = [\n  ...baseGroups,\n"
    end_marker = "  ...regionServiceConfigs,\n];"
    if start_marker not in text or end_marker not in text:
        raise RuntimeError("未找到 serviceConfigs 起止标记")
    s_idx = text.index(start_marker) + len(start_marker)
    e_idx = text.index(end_marker)
    services_body = text[s_idx:e_idx]

    blocks = {}
    pos = 0
    while pos < len(services_body):
        m = re.search(r"^  \{\n", services_body[pos:], re.M)
        if not m:
            break
        b_start = pos + m.start()
        m_end = re.search(r"^  \},(?:\n|$)", services_body[b_start:], re.M)
        if not m_end:
            raise RuntimeError("serviceConfigs 对象块未正确闭合")
        b_end = b_start + m_end.end()
        chunk = services_body[b_start:b_end]
        nm = re.search(r"name:\s*'([^']+)'", chunk)
        if not nm:
            raise RuntimeError("serviceConfigs 对象块缺少 name 字段")
        blocks[nm.group(1)] = chunk
        pos = b_end

    for name in DESIRED_SERVICE_ORDER:
        if name not in blocks:
            raise RuntimeError(f"上游缺少期望保留的策略组: {name}")

    # 过滤掉 REMOVED_SERVICES，其他上游未来新增的未知组保留在末尾避免误删
    extra_names = [k for k in blocks if k not in DESIRED_SERVICE_ORDER and k not in REMOVED_SERVICES]
    if extra_names:
        print(f"[提示] 检测到上游新增策略组，已暂留到 AdBlock 之前: {extra_names}")
        ordered = DESIRED_SERVICE_ORDER[:-1] + extra_names + [DESIRED_SERVICE_ORDER[-1]]
    else:
        ordered = DESIRED_SERVICE_ORDER

    new_services_body = "".join(blocks[n] for n in ordered)
    text = text[:s_idx] + new_services_body + text[e_idx:]

    # 5. 默认代理默认选中 自动选择（兼容新旧变量命名）
    text, c1 = re.subn(
        r"(    const defaultGroup = \{\n\s*\.\.\.selectBaseOption,\n\s*name: '默认代理',\n\s*proxies: [^\n]+\n)(\s*icon: `\$\{iconBaseUrl\}Proxy\.svg`,)",
        r"\1      ...(autoSelectGroupEnabled && { 'default-selected': '自动选择' }),\n\2",
        text,
        count=1,
    )
    if c1 != 1:
        raise RuntimeError("未找到极简模式 默认代理 锚点")

    text, c2 = re.subn(
        r"(  functionalGroups\.push\(\{\n\s*\.\.\.selectBaseOption,\n\s*name: '默认代理',\n\s*proxies: [^\n]+\n)(\s*icon: `\$\{iconBaseUrl\}Proxy\.svg`,)",
        r"\1    ...(baseGroupNames.includes('自动选择') && { 'default-selected': '自动选择' }),\n\2",
        text,
        count=1,
    )
    if c2 != 1:
        raise RuntimeError("未找到标准模式 默认代理 锚点")

    # 6. 去除非国内明文 DNS（兼容 foreignDns/foreignDNS 等大小写命名）
    text, d1 = re.subn(
        r"(const foreign(?:Dns|DNS) = )\['1\.1\.1\.1#默认代理', 'https://dns\.google/dns-query#默认代理'\];",
        r"\1['https://1.1.1.1/dns-query#默认代理', 'https://dns.google/dns-query#默认代理'];",
        text,
        count=1,
    )
    text, d2 = re.subn(
        r"(const default(?:Dns|DNS) = )\['114\.114\.114\.114#DIRECT', 'tls://223\.5\.5\.5#DIRECT', 'https://1\.12\.12\.12/dns-query#DIRECT'\];",
        r"\1['tls://223.5.5.5#DIRECT', 'https://1.12.12.12/dns-query#DIRECT'];",
        text,
        count=1,
    )
    text, d3 = re.subn(
        r"(const proxyServer(?:Dns|DNS) = )\['114\.114\.114\.114#DIRECT', 'tls://223\.5\.5\.5#DIRECT', 'https://doh\.pub/dns-query#DIRECT'\];",
        r"\1['tls://223.5.5.5#DIRECT', 'https://doh.pub/dns-query#DIRECT'];",
        text,
        count=1,
    )
    if not (d1 == 1 and d2 == 1 and d3 == 1):
        raise RuntimeError(f"DNS 锚点匹配失败: foreign={d1}, default={d2}, proxyServer={d3}")

    return text


def main() -> None:
    if len(sys.argv) != 3:
        print("用法: python3 patch_mihomo.py <input.js> <output.js>", file=sys.stderr)
        sys.exit(2)

    in_path, out_path = sys.argv[1], sys.argv[2]
    with open(in_path, "r", encoding="utf-8") as f:
        src = f.read()

    patched = apply_patch(src)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(patched)

    print(f"Patch applied successfully: {in_path} -> {out_path}")


if __name__ == "__main__":
    main()
