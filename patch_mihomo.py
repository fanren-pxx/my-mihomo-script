#!/usr/bin/env python3
"""
补丁引擎层：读取 profile.json 配置并调用上游适配层生成成品脚本。
用法:
  python3 patch_mihomo.py <upstream.js> [output.js] [profile.json]
"""

import json
import sys
from pathlib import Path

from adapters import upstream_aisouler as adapter


def main() -> None:
    if len(sys.argv) < 2:
        print("用法: python3 patch_mihomo.py <upstream.js> [output.js] [profile.json]", file=sys.stderr)
        sys.exit(2)

    upstream_path = Path(sys.argv[1])
    profile_path = Path(sys.argv[3]) if len(sys.argv) >= 4 else Path(__file__).parent / "profile.json"
    profile = json.loads(profile_path.read_text(encoding="utf-8"))
    output_path = Path(sys.argv[2]) if len(sys.argv) >= 3 else Path(profile["outputFile"])

    src = upstream_path.read_text(encoding="utf-8")
    src = adapter.replace_rule_options(src, profile)
    src = adapter.replace_region_order(src, profile)
    src = adapter.replace_region_aliases(src, profile)
    src = adapter.replace_service_configs(src, profile)
    src = adapter.replace_default_proxy_selection(src, profile)
    src = adapter.replace_dns_overrides(src, profile)

    output_path.write_text(src, encoding="utf-8")
    print(f"Patched successfully: {upstream_path} -> {output_path} (profile={profile_path.name})")


if __name__ == "__main__":
    main()
