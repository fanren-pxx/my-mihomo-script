const fs = require('fs');
const vm = require('vm');
const assert = require('assert');

const target = process.argv[2] || 'A佬改bettbox.js';
const code = fs.readFileSync(target, 'utf8');
const ctx = vm.createContext({ console });
vm.runInContext(code, ctx);

const { Compatible_With_Bettbox, ruleOptionsEnable, main } = vm.runInContext(
  '({ Compatible_With_Bettbox, ruleOptionsEnable, main })',
  ctx
);

const removed = ['Twitter', 'Reddit', 'Line', 'Netflix', 'PikPak', 'Spotify', 'Crypto', 'PayPal', 'Patreon', 'EHentai', '负载均衡', 'AI'];
const pgo = Compatible_With_Bettbox.policyGroupOptions;

assert.strictEqual(Compatible_With_Bettbox.ruleOptionsEnable, true, 'Compatible_With_Bettbox.ruleOptionsEnable must be true');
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

assert(pgNames.has('韩国') && pgNames.has('韩国-自动选择'), '韩国 groups missing');
assert.strictEqual(groups['默认代理']['default-selected'], undefined, '默认代理应保持 A 佬原版未强制覆盖');
assert.strictEqual(groups['Google']['default-selected'], '日本');
assert.strictEqual(groups['Gemini']['default-selected'], '日本');
assert.strictEqual(groups['Meta']['default-selected'], '美国');
assert.strictEqual(groups['Manus']['default-selected'], '美国');
assert.strictEqual(groups['Grok']['default-selected'], '美国');
assert.strictEqual(groups['GPT']['default-selected'], '美国');
assert.strictEqual(groups['Claude']['default-selected'], '美国');
for (const aiName of ['Gemini', 'Manus', 'Grok', 'GPT', 'Claude']) {
  const gp = groups[aiName].proxies;
  for (const mustHave of ['默认代理', '手动选择', '自动选择', '香港', '日本', '美国', '新加坡', '台湾', '韩国']) {
    assert(gp.includes(mustHave), `${aiName} 缺少同款选项: ${mustHave}`);
  }
}


assert.strictEqual(
  JSON.stringify(out.dns['nameserver']),
  JSON.stringify(['https://1.1.1.1/dns-query#默认代理', 'https://dns.google/dns-query#默认代理'])
);
assert.strictEqual(
  JSON.stringify(out.dns['default-nameserver']),
  JSON.stringify(['tls://223.5.5.5#DIRECT', 'https://1.12.12.12/dns-query#DIRECT'])
);
assert.strictEqual(
  JSON.stringify(out.dns['proxy-server-nameserver']),
  JSON.stringify(['tls://223.5.5.5#DIRECT', 'https://doh.pub/dns-query#DIRECT'])
);

assert(out.rules.some((r) => r.includes('DST-PORT,443') && r.endsWith(',REJECT')), 'QUIC block rule missing');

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

// Bettbox 动态开关联动测试
ruleOptionsEnable.Gemini = false;
ruleOptionsEnable.韩国 = false;
const toggled = main(mockConfig);
const toggledNames = new Set(toggled['proxy-groups'].map((g) => g.name));
assert(!toggledNames.has('Gemini'), 'Bettbox toggle Gemini=false failed');
assert(!toggledNames.has('韩国') && !toggledNames.has('韩国-自动选择'), 'Bettbox toggle 韩国=false failed');

console.log(`VERIFY PASSED: ${out['proxy-groups'].length} groups, ${rpNames.size} providers, ${out.rules.length} rules, ${pgo.length} Bettbox toggles.`);
