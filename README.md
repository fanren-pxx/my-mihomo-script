# A佬改bettbox（自动同步 & 分层解耦版）

每天 UTC 02:00（北京时间 10:00）自动从 `AIsouler/MyClash` 拉取最新 `Script/mihomoScript.js`，按 `profile.json` 中的个人习惯自动打补丁，通过 `node --check` 与 `verify_mihomo.js` 校验后自动提交生成 `A佬改bettbox.js`。

> 若上游大改源码导致锚点不匹配或校验未通过，工作流会直接报错中止，**保留上一版可用的 `A佬改bettbox.js`** 不会被覆盖。

## Bettbox 直接导入链接（已填好，直接复制）

```text
https://raw.githubusercontent.com/fanren-pxx/my-mihomo-script/main/A佬改bettbox.js
```

## 项目分层结构

- **配置层**：`profile.json`（单一数据源：个人习惯、删除组、排序、默认选中项、加密 DNS、上游地址与输出文件名）
- **上游适配层**：`adapters/upstream_aisouler.py`（仅封装 A 佬源码锚点与新旧变量名兼容）
- **引擎与校验层**：`patch_mihomo.py`、`verify_mihomo.js`（均动态读取同一份 `profile.json`）
- **编排层**：`.github/workflows/sync.yml`（零硬编码定时同步与校验工作流）

## 以后想改习惯

只需编辑 `profile.json`，再到 **Actions → Sync AIsouler mihomoScript → Run workflow** 手动运行一次即可生效。
