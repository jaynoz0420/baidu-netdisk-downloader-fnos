#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""用 CHANGELOG.md 的内容更新已有 Release 的说明"""
import importlib.util
import json
import os
import sys
import time
import urllib.error
import urllib.request

TOKEN = sys.argv[1] if len(sys.argv) > 1 else ""
API = "https://api.github.com"
OWNER, NAME = "jaynoz0420", "baidu-netdisk-downloader-fnos"
REPO = os.path.dirname(os.path.abspath(__file__))


def req(method, path, body=None, tries=4):
    data = json.dumps(body).encode() if body is not None else None
    for _ in range(tries):
        r = urllib.request.Request(API + path, data=data, method=method)
        r.add_header("Authorization", "Bearer " + TOKEN)
        r.add_header("Accept", "application/vnd.github+json")
        r.add_header("X-GitHub-Api-Version", "2022-11-28")
        r.add_header("User-Agent", "nasdl-relnotes")
        if data:
            r.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(r, timeout=45) as x:
                raw = x.read().decode()
                return x.status, (json.loads(raw) if raw else {})
        except urllib.error.HTTPError as e:
            raw = e.read().decode()
            try:
                j = json.loads(raw)
            except Exception:
                j = {"raw": raw[:200]}
            if e.code >= 500:
                time.sleep(2)
                continue
            return e.code, j
        except Exception:
            time.sleep(2)
            continue
    return 0, {}


def main():
    if not TOKEN:
        print("用法: python fix_releases.py <TOKEN>")
        return 1

    # 复用 publish3 里的 release_body
    spec = importlib.util.spec_from_file_location(
        "p3", os.path.join(REPO, "publish3.py"))
    p3 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(p3)

    print("=== 列出所有 Release ===")
    st, rels = req("GET", "/repos/%s/%s/releases?per_page=30" % (OWNER, NAME))
    if st != 200 or not isinstance(rels, list):
        print("  ✗ 读取失败 (%d)" % st)
        return 1
    print("  共 %d 个" % len(rels))

    fixed = 0
    for r in rels:
        tag = r.get("tag_name", "")
        ver = tag.lstrip("vV")
        rid = r.get("id")
        old = r.get("body") or ""
        new = p3.release_body(ver)

        # 已经正确就跳过
        if old.strip() == new.strip():
            print("  - %-10s 已是最新, 跳过" % tag)
            continue

        st2, res = req("PATCH", "/repos/%s/%s/releases/%s"
                       % (OWNER, NAME, rid), {
                           "body": new,
                           "name": tag,
                       })
        if st2 in (200, 201):
            print("  ✓ %-10s 已更新 (%d → %d 字符)"
                  % (tag, len(old), len(new)))
            fixed += 1
        else:
            print("  ✗ %-10s 失败 (%d): %s" % (tag, st2, str(res)[:100]))

    print()
    print("共更新 %d 个 Release" % fixed)
    return 0


if __name__ == "__main__":
    sys.exit(main())