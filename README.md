# mihomoScript 自动同步仓库

每天 UTC 02:00（北京时间 10:00）自动从 `AIsouler/MyClash` 拉取最新 `Script/mihomoScript.js`，执行 `patch_mihomo.py` 打上个人习惯补丁，并通过 `node --check` + `verify_mihomo.js` 校验后自动提交生成 `mihomoScript改.js`。

> 若某天 A 佬大改源码导致补丁对不上，Action 会直接报错停下并给你发邮件，**不会覆盖仓库里上一版可用的 `mihomoScript改.js`**。

## 3 步部署

1. 在 GitHub 新建一个 **Public** 仓库（例如 `my-mihomo-script`）。
2. 把本压缩包解压后的全部文件上传到仓库根目录（**包含隐藏文件夹 `.github/workflows/sync.yml`**）。
3. 打开仓库的 **Settings → Actions → General → Workflow permissions**，选择 **Read and write permissions** 并保存；然后进入 **Actions → Sync AIsouler mihomoScript → Run workflow** 手动跑第一次。

## Bettbox 订阅链接

跑完一次后，直接把下面链接填进 Bettbox 的覆写脚本 URL（替换 `<你的GitHub用户名>` 和 `<仓库名>`）：

```text
https://cdn.jsdelivr.net/gh/<你的GitHub用户名>/<仓库名>@main/mihomoScript改.js
```

## 以后想改习惯怎么办

只需编辑仓库里的 `patch_mihomo.py`（如调整 `DESIRED_SERVICE_ORDER` 或 `REMOVED_SERVICES`），再手动点一次 **Run workflow** 即可。
