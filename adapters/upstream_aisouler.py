"""
上游适配层：仅负责 AIsouler/MyClash mihomoScript.js 的源码锚点匹配、块解析与版本兼容。
不包含任何个人策略或写死的分组清单。
"""

import re


def _format_js_array(items: list[str]) -> str:
    return "[" + ", ".join(repr(x) for x in items) + "]"


def _format_provider(name: str, cfg: dict) -> str:
    base = "domainRuleProviderBase" if cfg["kind"] == "domain" else "ipCidrRuleProviderBase"
    key = f"'{name}'" if "-" in name else name
    return (
        f"      {key}: {{\n"
        f"        ...{base},\n"
        f"        url: `${{ruleSetBaseUrl}}{cfg['path']}`,\n"
        f"        path: '{cfg['local']}',\n"
        f"        'path-in-bundle': '{cfg['bundle']}',\n"
        f"      }},"
    )


def _format_service_block(svc: dict) -> str:
    providers_str = "\n".join(_format_provider(k, v) for k, v in svc["providers"].items())
    icon_line = svc["iconExpr"] if "iconExpr" in svc else repr(svc["icon"])
    rules_line = _format_js_array(svc["rules"])
    ip_line = f"\n    ipRules: {_format_js_array(svc['ipRules'])}," if svc.get("ipRules") else ""
    priority_line = "    priority: true,\n" if svc.get("priority") else ""
    return (
        f"  {{\n"
        f"    name: '{svc['name']}',\n"
        f"    baseOption: selectBaseOption,\n"
        f"{priority_line}"
        f"    defaultSelected: '{svc['defaultSelected']}',\n"
        f"    providers: {{\n"
        f"{providers_str}\n"
        f"    }},\n"
        f"    icon: {icon_line},\n"
        f"    rules: {rules_line},{ip_line}\n"
        f"  }},\n"
    )


def parse_service_blocks(services_body: str) -> dict[str, str]:
    blocks = {}
    pos = 0
    while pos < len(services_body):
        m = re.search(r"^  (?:createFunctionalGroupConfig\('([^']+)',\s*\{|\{\n)", services_body[pos:], re.M)
        if not m:
            break
        b_start = pos + m.start()
        factory_name = m.group(1)
        if factory_name is not None:
            # Find matching closing `}),` on same line or indented line
            if services_body[b_start + m.end() - m.start():].splitlines()[0].rstrip().endswith("}),"):
                nl = services_body.find("\n", b_start)
                b_end = len(services_body) if nl == -1 else nl + 1
            else:
                m_end = re.search(r"^  \}\),(?:\n|$)", services_body[b_start:], re.M)
                if not m_end:
                    raise RuntimeError(f"上游 functionalGroupConfigs 工厂调用未正确闭合: {factory_name}")
                b_end = b_start + m_end.end()
            chunk = services_body[b_start:b_end]
            blocks[factory_name] = chunk
        else:
            m_end = re.search(r"^  \},(?:\n|$)", services_body[b_start:], re.M)
            if not m_end:
                raise RuntimeError("上游 serviceConfigs 对象块未正确闭合")
            b_end = b_start + m_end.end()
            chunk = services_body[b_start:b_end]
            nm = re.search(r"name:\s*'([^']+)'", chunk)
            if not nm:
                raise RuntimeError("上游 serviceConfigs 对象块缺少 name 字段")
            blocks[nm.group(1)] = chunk
        pos = b_end
    return blocks


def replace_rule_options(text: str, profile: dict) -> str:
    pattern = re.compile(r"(  // 以下为分流策略配置\n)(.*?)(  // (?:节点|地区)策略组\n)", re.S)
    m = pattern.search(text)
    if not m:
        raise RuntimeError("未找到 ruleOptionsEnable 分流策略配置区块")

    # 从原区块提取已有注释，保持上游注释不丢失
    comments = {}
    for line in m.group(2).splitlines():
        cm = re.match(r"\s*([^:\s]+):\s*(?:true|false),\s*//\s*(.+)", line)
        if cm:
            comments[cm.group(1)] = cm.group(2).strip()
    for grp in profile["splitAi"]["groups"]:
        comments[grp["name"]] = grp.get("comment", grp["name"])
    for grp in profile.get("extraServices", []):
        comments[grp["name"]] = grp.get("comment", grp["name"])

    lines = []
    for name in profile["desiredServiceOrder"]:
        comment = comments.get(name, name)
        lines.append(f"  {name}: true, // {comment}")
    new_body = "\n".join(lines) + "\n\n"
    text = text[: m.start(2)] + new_body + text[m.end(2) :]

    for opt_name, cfg in profile["enableOptions"].items():
        val = "true" if cfg["value"] else "false"
        pat = re.compile(rf"(\s*{re.escape(opt_name)}:\s*)(?:true|false)(,[^\n]*)")
        text, cnt = pat.subn(rf"\g<1>{val}\2", text, count=1)
        if cnt != 1:
            raise RuntimeError(f"未找到 ruleOptionsEnable.{opt_name}")
    return text


def _reorder_node_group_array(text: str, profile: dict) -> str | None:
    m = re.search(r"(const (?:nodeGroupConfigs|nodeGroupDefinitions) = \[\n)(.*?)(\n\];)", text, re.S)
    if not m:
        return None
    body = m.group(2)
    blocks = []
    pos = 0
    while pos < len(body):
        ms = re.search(r"^  \{\n", body[pos:], re.M)
        if not ms:
            break
        b_start = pos + ms.start()
        me = re.search(r"^  \},", body[b_start:], re.M)
        if not me:
            raise RuntimeError("nodeGroupDefinitions 对象块未正确闭合")
        b_end = b_start + me.end()
        chunk = body[b_start:b_end]
        nm = re.search(r"name:\s*(?:'([^']+)'|(\w+))", chunk)
        if not nm:
            raise RuntimeError("nodeGroupDefinitions 对象块缺少 name 字段")
        key = nm.group(1) or nm.group(2)
        blocks.append((key, chunk))
        pos = b_end

    order = [
        *profile["regionOrderBeforeHighRate"],
        "highRateGroupName",
        profile["regionAfterHighRate"],
        "lowRateGroupName",
        "homeGroupName",
    ]
    rank = {name: i for i, name in enumerate(order)}
    ordered = sorted(blocks, key=lambda kv: rank.get(kv[0], len(order)))
    rebuilt = "\n".join(chunk for _, chunk in ordered)
    return text[: m.start(2)] + rebuilt + text[m.end(2) :]


def replace_region_order(text: str, profile: dict) -> str:
    reordered = _reorder_node_group_array(text, profile)
    if reordered is not None:
        return reordered

    before_list = _format_js_array(profile["regionOrderBeforeHighRate"])
    after_name = profile["regionAfterHighRate"]

    candidates = [
        (
            "const allNodeGroupDefinitions = [...regionDefinitions, ...rateNodeGroupDefinitions, ...homeNodeGroupDefinitions];",
            f"""const allNodeGroupDefinitions = [
  ...regionDefinitions.filter((r) => {before_list}.includes(r.name)),
  rateNodeGroupDefinitions.find((r) => r.name === highRateGroupName),
  regionDefinitions.find((r) => r.name === '{after_name}'),
  rateNodeGroupDefinitions.find((r) => r.name === lowRateGroupName),
  ...homeNodeGroupDefinitions,
];""",
        ),
        (
            "const allRegionDefinitions = [...regionDefinitions, ...rateRegionDefinitions, ...homeRegionDefinitions];",
            f"""const allRegionDefinitions = [
  ...regionDefinitions.filter((r) => {before_list}.includes(r.name)),
  rateRegionDefinitions.find((r) => r.name === highRateRegionName),
  regionDefinitions.find((r) => r.name === '{after_name}'),
  rateRegionDefinitions.find((r) => r.name === lowRateRegionName),
  ...homeRegionDefinitions,
];""",
        ),
    ]
    for old, new in candidates:
        if old in text:
            return text.replace(old, new, 1)
    raise RuntimeError("未找到上游节点策略组定义（nodeGroupDefinitions / allNodeGroupDefinitions / allRegionDefinitions）")


def replace_service_configs(text: str, profile: dict) -> str:
    # 先处理默认选中地区（兼容原生对象块与 createFunctionalGroupConfig 工厂调用）
    for svc_name, default_target in profile["defaultSelected"].items():
        obj_pat = re.compile(
            rf"(  \{{\n    name: '{re.escape(svc_name)}',\n    baseOption: selectBaseOption,\n)(    providers: \{{)"
        )
        text, cnt = obj_pat.subn(rf"\1    defaultSelected: '{default_target}',\n\2", text, count=1)
        if cnt == 1:
            continue
        fac_pat = re.compile(
            rf"(  createFunctionalGroupConfig\('{re.escape(svc_name)}',\s*\{{)(.*?)(\s*\}}\),(?:\n|$))",
            re.S,
        )
        fm = fac_pat.search(text)
        if not fm:
            raise RuntimeError(f"未找到策略组 {svc_name} 以注入 defaultSelected")
        opts = fm.group(2)
        if re.search(r"defaultSelected\s*:", opts):
            opts = re.sub(r"defaultSelected\s*:\s*(?:'[^']*'|\[[^\]]*\])", f"defaultSelected: '{default_target}'", opts, count=1)
        else:
            sep = ", " if "\n" not in opts else "\n    "
            stripped = opts.rstrip()
            if stripped.endswith(","):
                opts = f"{stripped}{sep}defaultSelected: '{default_target}',"
            else:
                opts = f"{stripped}, defaultSelected: '{default_target}'" if "\n" not in opts else f"{stripped},\n    defaultSelected: '{default_target}',"
        text = text[: fm.start(2)] + opts + text[fm.end(2) :]

    # 替换目标组（AI）为拆分后的多个组（兼容原生对象块与 createFunctionalGroupConfig 工厂调用）
    target = profile["splitAi"]["targetGroup"]
    split_blocks = "".join(_format_service_block(g) for g in profile["splitAi"]["groups"])
    ai_pat = re.compile(rf"  \{{\n    name: '{re.escape(target)}',\n.*?  \}},\n", re.S)
    text, cnt = ai_pat.subn(split_blocks, text, count=1)
    if cnt != 1:
        ai_fac_pat = re.compile(
            rf"  createFunctionalGroupConfig\('{re.escape(target)}',\s*\{{.*?\n  \}}\),\n",
            re.S,
        )
        text, cnt = ai_fac_pat.subn(split_blocks, text, count=1)
        if cnt != 1:
            ai_fac_1l = re.compile(rf"  createFunctionalGroupConfig\('{re.escape(target)}',\s*\{{[^\n]*\}}\),\n")
            text, cnt = ai_fac_1l.subn(split_blocks, text, count=1)
    if cnt != 1:
        raise RuntimeError(f"未找到待拆分的上游策略组: {target}")

    # 解析并按配置顺序重组 serviceConfigs，过滤掉 removedServices
    if "const functionalGroupConfigs = [\n" in text:
        start_marker = "const functionalGroupConfigs = [\n"
        s_idx = text.index(start_marker) + len(start_marker)
        e_idx = text.index("];\n", s_idx)
    else:
        start_marker = "const serviceConfigs = [\n  ...baseGroups,\n"
        end_marker = next((m for m in ("  ...nodeServiceConfigs,\n];", "  ...regionServiceConfigs,\n];") if m in text), None)
        if start_marker not in text or end_marker is None:
            raise RuntimeError("未找到 serviceConfigs 起止标记")
        s_idx = text.index(start_marker) + len(start_marker)
        e_idx = text.index(end_marker)

    blocks = parse_service_blocks(text[s_idx:e_idx])
    for extra in profile.get("extraServices", []):
        blocks[extra["name"]] = _format_service_block(extra)
    desired = profile["desiredServiceOrder"]
    removed = set(profile["removedServices"])
    for name in desired:
        if name not in blocks:
            raise RuntimeError(f"上游缺少期望保留的策略组: {name}")

    # 未来上游新增的未知组暂留在 AdBlock 前，避免静默误删
    extras = [k for k in blocks if k not in desired and k not in removed]
    if extras:
        print(f"[提示] 检测到上游新增策略组，已暂留到末尾组之前: {extras}")
        ordered = desired[:-1] + extras + [desired[-1]]
    else:
        ordered = desired

    return text[:s_idx] + "".join(blocks[n] for n in ordered) + text[e_idx:]


def replace_dns_overrides(text: str, profile: dict) -> str:
    dns = profile["dnsOverrides"]
    mappings = [
        ("foreign", r"(const foreign(?:Dns|DNS) = )\[[^\]]+\];"),
        ("default", r"(const default(?:Dns|DNS) = )\[[^\]]+\];"),
        ("proxyServer", r"(const proxyServer(?:Dns|DNS) = )\[[^\]]+\];"),
    ]
    for key, regex in mappings:
        arr = _format_js_array(dns[key])
        text, cnt = re.subn(regex, rf"\g<1>{arr};", text, count=1)
        if cnt != 1:
            raise RuntimeError(f"DNS 锚点匹配失败: {key}")
    return text


def replace_default_proxy_selection(text: str, profile: dict) -> str:
    target = profile.get("defaultProxySelected")
    if not target:
        return text

    text, c1 = re.subn(
        rf"([ \t]*const defaultGroup = \{{\n\s*\.\.\.selectBaseOption,\n\s*name: '默认代理',\n\s*proxies: [^\n]+\n)([ \t]*)(icon: `\$\{{iconBaseUrl\}}Proxy\.svg`,)",
        rf"\1\2...(autoSelectGroupEnabled && {{ 'default-selected': '{target}' }}),\n\2\3",
        text,
        count=1,
    )
    if c1 != 1:
        raise RuntimeError("未找到极简模式 默认代理 锚点")

    text, c2 = re.subn(
        rf"([ \t]*functionalGroups\.push\(\{{\n\s*\.\.\.selectBaseOption,\n\s*name: '默认代理',\n\s*proxies: [^\n]+\n)([ \t]*)(icon: `\$\{{iconBaseUrl\}}Proxy\.svg`,)",
        rf"\1\2...(baseGroupNames.includes('{target}') && {{ 'default-selected': '{target}' }}),\n\2\3",
        text,
        count=1,
    )
    if c2 != 1:
        raise RuntimeError("未找到标准模式 默认代理 锚点")

    return text

def replace_region_aliases(text: str, profile: dict) -> str:
    alias_map = profile.get("regionRegexAppend") or {}
    if not alias_map:
        return text
    for region_name, aliases in alias_map.items():
        if not aliases:
            continue
        extra = "|".join(re.escape(a) for a in aliases)
        pat = re.compile(
            rf"(name:\s*'{re.escape(region_name)}',\s*\n(?:[^}}]*?\n)?\s*regex:\s*\n?\s*/)(.*?)(/i,)",
            re.S,
        )
        m = pat.search(text)
        if not m:
            raise RuntimeError(f"未找到地区策略组 {region_name} 的 regex 定义")
        body = m.group(2)
        if f"|{extra}" in body:
            continue
        text = text[: m.start(2)] + body + "|" + extra + text[m.end(2) :]

    excl_map = profile.get("regionRelayExclude") or {}
    if excl_map:
        lines = []
        for excl_region, aliases in excl_map.items():
            if not aliases:
                continue
            pat_str = "|".join(re.escape(a) for a in aliases)
            lines.append(
                f"  if (/{pat_str}/.test(proxyName)) {{\n"
                f"    matchedNodeGroups = matchedNodeGroups.filter((item) => item.name !== '{excl_region}');\n"
                f"  }}"
            )
        if lines:
            inject = "\n".join(lines) + "\n"
            text, cnt = re.subn(
                r"(  )const (matchedNodeGroups = nodeGroupConfigs\.filter\(\(\w+\) => \w+\.regex\.test\(proxyName\)\);\n)",
                rf"\1let \2{inject}",
                text,
                count=1,
            )
            if cnt != 1:
                raise RuntimeError("未找到 getMatchedNodeGroups 匹配锚点")
    return text