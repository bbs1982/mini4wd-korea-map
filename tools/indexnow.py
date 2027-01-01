#!/usr/bin/env python3
"""IndexNow 제출: python3 tools/indexnow.py URL... (네이버·빙 알림)"""
import json, sys, urllib.request
KEY="f730401db59f4e27917ef2b58d2495e1"
urls=sys.argv[1:]
if not urls:
    print("사용법: python3 tools/indexnow.py https://kaboommap.com/ko/guide/xx.html ..."); raise SystemExit
body=json.dumps({"host":"kaboommap.com","key":KEY,"keyLocation":f"https://kaboommap.com/{KEY}.txt","urlList":urls}).encode()
for ep in ["https://searchadvisor.naver.com/indexnow","https://www.bing.com/indexnow"]:
    try:
        req=urllib.request.Request(ep,data=body,headers={"Content-Type":"application/json"})
        print(ep, urllib.request.urlopen(req,timeout=20).status)
    except Exception as e:
        print(ep, "실패", e)
