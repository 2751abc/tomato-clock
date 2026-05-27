"""从 LifeCanvas WordPress REST API 获取所有论文标题"""
import json
import urllib.request
import ssl

OUTPUT_DIR = r"D:\Claude code\cursor\cursor\first cc (copy)\文献合集（lifecanvas）"
API_BASE = "https://lifecanvastech.com/wp-json/wp/v2/publications_dir_ltg"

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Referer": "https://lifecanvastech.com/publications/",
    "Origin": "https://lifecanvastech.com",
    "Connection": "keep-alive",
}

all_titles = []
for page in [1, 2]:
    url = f"{API_BASE}?per_page=100&page={page}"
    req = urllib.request.Request(url, headers=HEADERS)
    resp = urllib.request.urlopen(req, timeout=30, context=ctx)
    data = json.loads(resp.read())
    for item in data:
        title = item.get("title", {}).get("rendered", "")
        title = title.replace("&#8217;", "'").replace("&#8211;", "-").replace("&#038;", "&")
        title = title.replace("&#8220;", "\"").replace("&#8221;", "\"").replace("&#8230;", "...")
        title = title.replace("&#8216;", "'").replace("&#8212;", "--").replace("&#160;", " ")
        all_titles.append(title)
    print(f"第 {page} 页获取到 {len(data)} 条")

output_file = OUTPUT_DIR + "\\titles.json"
with open(output_file, "w", encoding="utf-8") as f:
    json.dump(all_titles, f, ensure_ascii=False, indent=2)

print(f"成功保存 {len(all_titles)} 篇论文标题")
for i, t in enumerate(all_titles[:3]):
    print(f"  [{i+1}] {t[:100]}")
print(f"  ... 等共 {len(all_titles)} 篇")
