"""快速扫描 168 篇论文的 OA 状态和可用 PDF 链接"""
import json, os, re, ssl, time, sys, urllib.request, urllib.parse
from pathlib import Path

if sys.platform == 'win32':
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except:
        pass

OUTPUT_DIR = Path(r"D:\Claude code\cursor\cursor\first cc (copy)\文献合集（lifecanvas）")
TITLES_FILE = OUTPUT_DIR / "titles.json"
SCAN_FILE = OUTPUT_DIR / "scan_results.json"
UNPAYWALL_EMAIL = "leixin@lifecanvastech.com"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

def http_get(url, timeout=20):
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            resp = urllib.request.urlopen(req, timeout=timeout, context=ctx)
            return resp.read()
        except Exception as e:
            if attempt == 2:
                return None
            time.sleep(2 * (attempt + 1))

def search_crossref(title):
    query = urllib.parse.quote(title[:200])
    url = f"https://api.crossref.org/works?query={query}&rows=5"
    data = http_get(url)
    if not data:
        return None
    try:
        items = json.loads(data).get("message", {}).get("items", [])
        if not items:
            return None
        best = None
        for item in items:
            doi = item.get("DOI", "")
            if not doi:
                continue
            if re.search(r'\.s\d+$|suppl|supplementary', doi, re.I):
                continue
            best = item
            break
        if not best:
            best = items[0]
        return {
            "doi": best.get("DOI"),
            "title": best.get("title", [""])[0],
            "publisher": best.get("publisher", ""),
            "type": best.get("type", ""),
        }
    except:
        return None

def check_unpaywall(doi):
    if not doi:
        return None
    url = f"https://api.unpaywall.org/v2/{doi}?email={UNPAYWALL_EMAIL}"
    data = http_get(url)
    if not data:
        return None
    try:
        result = json.loads(data)
        best_loc = result.get("best_oa_location") or {}
        # 收集所有 OA locations
        all_pdf_urls = []
        all_hosts = []
        for loc in result.get("oa_locations", []):
            pdf = loc.get("url_for_pdf") or loc.get("url")
            host = loc.get("host_type", "unknown")
            repo = loc.get("repository_institution", "")
            if pdf:
                all_pdf_urls.append({"url": pdf, "host": host, "repo": repo})
            if host not in all_hosts:
                all_hosts.append(host)
        return {
            "is_oa": result.get("is_oa", False),
            "oa_status": result.get("oa_status", "closed"),
            "best_pdf_url": best_loc.get("url_for_pdf"),
            "best_url": best_loc.get("url"),
            "best_host": best_loc.get("host_type", ""),
            "all_pdf_urls": all_pdf_urls,
            "all_hosts": all_hosts,
        }
    except:
        return None

def main():
    with open(TITLES_FILE, "r", encoding="utf-8") as f:
        titles = json.load(f)

    print(f"扫描 {len(titles)} 篇论文的 OA 状态...")

    results = []
    done_titles = set()
    if SCAN_FILE.exists():
        with open(SCAN_FILE, "r", encoding="utf-8") as f:
            results = json.load(f)
        done_titles = {r["title"] for r in results}
        print(f"已扫描 {len(done_titles)} 篇，从断点继续...")

    for i, title in enumerate(titles):
        if title in done_titles:
            continue

        print(f"\r[{i+1}/{len(titles)}] {title[:80]}...", end="")
        result = {"title": title}

        try:
            cr = search_crossref(title)
            if cr and cr.get("doi"):
                result["doi"] = cr["doi"]
                result["publisher"] = cr.get("publisher", "")
                uw = check_unpaywall(result["doi"])
                if uw:
                    result.update(uw)
        except Exception as e:
            result["error"] = str(e)

        results.append(result)

        if (i + 1) % 20 == 0:
            with open(SCAN_FILE, "w", encoding="utf-8") as f:
                json.dump(results, f, ensure_ascii=False, indent=2)
            oa = sum(1 for r in results if r.get("is_oa"))
            with_pdf = sum(1 for r in results if r.get("best_pdf_url"))
            print(f"\n  >>> 已扫描 {i+1}/{len(titles)}, OA: {oa}, 有PDF链接: {with_pdf}")

        time.sleep(0.8)  # Crossref + Unpaywall 速率限制

    with open(SCAN_FILE, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    # 统计
    oa = sum(1 for r in results if r.get("is_oa"))
    with_pdf = sum(1 for r in results if r.get("best_pdf_url"))
    by_status = {}
    by_host = {}
    for r in results:
        s = r.get("oa_status", "unknown")
        by_status[s] = by_status.get(s, 0) + 1
        for h in r.get("all_hosts", []):
            by_host[h] = by_host.get(h, 0) + 1

    print(f"\n\n===== 扫描完成 =====")
    print(f"总计: {len(results)} 篇")
    print(f"有OA版本: {oa} 篇 ({oa*100//len(results)}%)")
    print(f"有直接PDF链接: {with_pdf} 篇")
    print(f"OA状态分布: {json.dumps(by_status, ensure_ascii=False)}")
    print(f"OA来源分布: {json.dumps(by_host, ensure_ascii=False)}")

if __name__ == "__main__":
    main()
