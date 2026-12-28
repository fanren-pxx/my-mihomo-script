const fs = require('fs');
const path = require('path');
const vm = require('vm');
const assert = require('assert');

// 校验层与补丁层共享同一份单一数据源 profile.json
const profilePath = process.argv[3] || path.join(__dirname, 'profile.json');
const profile = JSON.parse(fs.readFileSync(profilePath, 'utf8'));
const target = process.argv[2] || profile.outputFile;

const code = fs.readFileSync(target, 'utf8');
const ctx = vm.createContext({ console });
vm.runInContext(code, ctx);

const { Compatible_With_Bettbox, ruleOptionsEnable, main } = vm.runInContext(
  '({ Compatible_With_Bettbox, ruleOptionsEnable, main })',
  ctx
);

const removed = [
  ...profile.removedServices,
  ...(profile.deprecatedRemovedForVerify || []),
  profile.splitAi.targetGroup,
];
const pgo = Compatible_With_Bettbox.policyGroupOptions;

assert.strictEqual(Compatible_With_Bettbox.ruleOptionsEnable, true, 'Bettbox ruleOptionsEnable must be true');
for (const r of removed) {
  assert(!pgo.includes(r), `${r} should not be in policyGroupOptions`);
  assert(!(r in ruleOptionsEnable), `${r} should not be in ruleOptionsEnable`);
}
for (const name of pgo) {
  assert(name in ruleOptionsEnable, `${name} missing from ruleOptionsEnable`);
}

const mockConfig = {
  proxies: [
    { name: 'HK 01', type: 'ss', server: 'hk.example.net', port: 443 },
    { name: 'JP 01', type: 'ss', server: 'jp.example.net', port: 443 },
    { name: 'US 01', type: 'ss', server: 'us.example.net', port: 443 },
    { name: 'SG 01', type: 'ss', server: 'sg.example.net', port: 443 },
    { name: 'TW 01', type: 'ss', server: 'tw.example.net', port: 443 },
    { name: 'KR 首尔 01', type: 'ss', server: 'kr.example.net', port: 443 },
    { name: 'HK 0.2倍 低倍', type: 'ss', server: 'low.example.net', port: 443 },
    { name: 'JP 2倍 家宽', type: 'ss', server: 'home.example.net', port: 443 },
    { name: 'DE 法兰克福 01', type: 'ss', server: 'de.example.net', port: 443 },
  ],
  dns: { nameserver: ['https://1.1.1.1/dns-query'] },
};

const out = main(mockConfig);
const groups = Object.fromEntries(out['proxy-groups'].map((g) => [g.name, g]));
const rpNames = new Set(Object.keys(out['rule-providers']));
const pgNames = new Set(Object.keys(groups));
const builtins = new Set(['DIRECT', 'REJECT', 'REJECT-DROP', 'PASS']);

// 验证默认代理 default-selected（来自 profile.json）
if (profile.defaultProxySelected) {
  assert.strictEqual(
    groups['默认代理']['default-selected'],
    profile.defaultProxySelected,
    `默认代理应默认选中 ${profile.defaultProxySelected}`
  );
}

// 验证分流策略组顺序严格匹配 profile.desiredServiceOrder
const actualServiceOrder = out['proxy-groups'].map((g) => g.name).filter((n) => profile.desiredServiceOrder.includes(n));
assert.strictEqual(JSON.stringify(actualServiceOrder), JSON.stringify(profile.desiredServiceOrder), `策略组顺序不匹配: ${actualServiceOrder}`);

// 验证基础组默认地区与拆分 AI 组
for (const [name, expected] of Object.entries(profile.defaultSelected)) {
  assert.strictEqual(groups[name]['default-selected'], expected, `${name} default-selected mismatch`);
}
for (const grp of [...profile.splitAi.groups, ...(profile.extraServices || [])]) {
  assert(pgNames.has(grp.name), `Missing custom group ${grp.name}`);
  assert.strictEqual(groups[grp.name]['default-selected'], grp.defaultSelected, `${grp.name} default-selected mismatch`);
  for (const mustHave of ['默认代理', '手动选择', '自动选择', '香港', '日本', '美国', '新加坡', '台湾', '韩国']) {
    assert(groups[grp.name].proxies.includes(mustHave), `${grp.name} 缺少同款选项: ${mustHave}`);
  }
}

// 验证 priority: true 的分流组规则排在 Google 规则之前
const googleRuleIdx = out.rules.findIndex((r) => r === 'RULE-SET,google,Google');
for (const grp of [...profile.splitAi.groups, ...(profile.extraServices || [])]) {
  if (!grp.priority) continue;
  for (const r of grp.rules || []) {
    const idx = out.rules.indexOf(r);
    assert(idx !== -1 && (googleRuleIdx === -1 || idx < googleRuleIdx), `Priority rule must precede Google: ${r}`);
  }
}

// 验证中转简称别名归类（如 港美 -> 美国）
if (profile.regionRegexAppend) {
  const aliasProxies = [];
  for (const [region, aliases] of Object.entries(profile.regionRegexAppend)) {
    for (const alias of aliases) {
      aliasProxies.push({ name: `[ prprCloud ] - 🇭🇰 ${alias} Astound 09K`, type: 'vmess', server: 'relay.example.net', port: 443, __expected: region, __alias: alias });
    }
  }
  const aliasOut = main({
    proxies: aliasProxies.map(({ __expected, __alias, ...p }) => p),
    dns: { nameserver: ['https://1.1.1.1/dns-query'] },
  });
  const aliasGroups = Object.fromEntries(aliasOut['proxy-groups'].map((g) => [g.name, g]));
  for (const p of aliasProxies) {
    assert(aliasGroups[p.__expected], `Missing target region group ${p.__expected} for ${p.name}`);
    assert(aliasGroups[p.__expected].proxies.some((n) => n.includes(p.__alias)), `${p.name} should be in ${p.__expected}`);
    if (aliasGroups['香港']) {
      assert(!aliasGroups['香港'].proxies.some((n) => n.includes(p.__alias)), `${p.name} should NOT be in 香港`);
    }
    if (aliasGroups['其他节点']) {
      assert(!aliasGroups['其他节点'].proxies.some((n) => n.includes(p.__alias)), `${p.name} should not fall into 其他节点`);
    }
  }
}

// 验证 DNS 与 QUIC
assert.strictEqual(JSON.stringify(out.dns['nameserver']), JSON.stringify(profile.dnsOverrides.foreign));
assert.strictEqual(JSON.stringify(out.dns['default-nameserver']), JSON.stringify(profile.dnsOverrides.default));
assert.strictEqual(JSON.stringify(out.dns['proxy-server-nameserver']), JSON.stringify(profile.dnsOverrides.proxyServer));
if (profile.enableOptions['屏蔽代理QUIC流量']?.value) {
  assert(out.rules.some((r) => r.includes('DST-PORT,443') && r.endsWith(',REJECT')), 'QUIC block rule missing');
}

// 验证规则集引用零缺失、零冗余
const usedRps = new Set();
for (const rule of out.rules) {
  for (const m of rule.matchAll(/RULE-SET,([^,)]+)/g)) {
    assert(rpNames.has(m[1]), `Missing rule-provider ${m[1]}`);
    usedRps.add(m[1]);
  }
  const parts = rule.split(',');
  if (['RULE-SET', 'DOMAIN', 'DOMAIN-SUFFIX', 'DOMAIN-KEYWORD'].includes(parts[0])) {
    assert(pgNames.has(parts[2]) || builtins.has(parts[2]), `Missing target ${parts[2]}`);
  } else if (parts[0] === 'MATCH') {
    assert(pgNames.has(parts[1]) || builtins.has(parts[1]), `Missing MATCH target ${parts[1]}`);
  }
}
for (const f of out.dns['fake-ip-filter']) {
  if (f.startsWith('rule-set:')) usedRps.add(f.slice(9));
}
for (const k of Object.keys(out.dns['nameserver-policy'])) {
  if (k.startsWith('rule-set:')) usedRps.add(k.slice(9));
}
const unusedRps = [...rpNames].filter((n) => !usedRps.has(n));
assert.strictEqual(unusedRps.length, 0, `Unused rule-providers: ${unusedRps}`);

// 验证 Bettbox 动态开关联动
const firstSplit = profile.splitAi.groups[0].name;
ruleOptionsEnable[firstSplit] = false;
ruleOptionsEnable['韩国'] = false;
const toggled = main(mockConfig);
const toggledNames = new Set(toggled['proxy-groups'].map((g) => g.name));
assert(!toggledNames.has(firstSplit), `Bettbox toggle ${firstSplit}=false failed`);
assert(!toggledNames.has('韩国') && !toggledNames.has('韩国-自动选择'), 'Bettbox toggle 韩国=false failed');

console.log(`VERIFY PASSED: ${out['proxy-groups'].length} groups, ${rpNames.size} providers, ${out.rules.length} rules, ${pgo.length} Bettbox toggles.`);
