"""
LifeCanvas 出版物批量下载脚本 v2
- Crossref 查找 DOI
- Unpaywall 检查开放获取
- Semantic Scholar 搜索 OA
- PubMed Central 直接下载
- 多源尝试下载 PDF
"""
import json, os, re, ssl, time, sys, urllib.request, urllib.parse
from pathlib import Path

if sys.platform == 'win32':
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except:
        pass

OUTPUT_DIR = Path(r"D:\Claude code\cursor\cursor\first cc (copy)\文献合集（lifecanvas）")
TITLES_FILE = OUTPUT_DIR / "titles.json"
RESULTS_FILE = OUTPUT_DIR / "download_results.json"
DELAY = 2.5  # API 间隔
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
UNPAYWALL_EMAIL = "leixin@lifecanvastech.com"

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

def http_get(url, headers=None, timeout=20):
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers=headers or {})
            req.add_header("User-Agent", USER_AGENT)
            resp = urllib.request.urlopen(req, timeout=timeout, context=ctx)
            return resp.read()
        except Exception as e:
            if hasattr(e, 'code') and e.code == 429:
                time.sleep(10 * (attempt + 1))
            if attempt == 2:
                return None
            time.sleep(3 * (attempt + 1))

def search_crossref(title):
    query = urllib.parse.quote(title[:200])
    url = f"https://api.crossref.org/works?query={query}&rows=5"
    data = http_get(url)
    if not data:
        return None
    try:
        results = json.loads(data)
        items = results.get("message", {}).get("items", [])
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
            "url": best.get("URL", ""),
            "type": best.get("type", ""),
        }
    except:
        return None

def search_semanticscholar(title):
    query = urllib.parse.quote(title[:200])
    url = f"https://api.semanticscholar.org/graph/v1/paper/search?query={query}&limit=3&fields=title,externalIds,openAccessPdf,publicationVenue,year"
    data = http_get(url)
    if not data:
        return None
    try:
        results = json.loads(data)
        papers = results.get("data", [])
        if not papers:
            return None
        best = papers[0]
        ext_ids = best.get("externalIds", {})
        oa = best.get("openAccessPdf")
        return {
            "doi": ext_ids.get("DOI"),
            "title": best.get("title", ""),
            "venue": best.get("publicationVenue", ""),
            "year": best.get("year"),
            "oa_url": oa.get("url") if oa else None,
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
        return {
            "is_oa": result.get("is_oa", False),
            "oa_status": result.get("oa_status", "closed"),
            "pdf_url": best_loc.get("url_for_pdf") or best_loc.get("url"),
            "host_type": best_loc.get("host_type", ""),
            "license": best_loc.get("license", ""),
        }
    except:
        return None

def try_pmc(doi):
    """尝试通过 PubMed Central 获取 PDF"""
    if not doi:
        return None
    # PMC API: 通过 DOI 查找 PMCID
    id_url = f"https://www.ncbi.nlm.nih.gov/pmc/utils/idconv/v1.0/?ids={doi}&format=json"
    data = http_get(id_url)
    if not data:
        return None
    try:
        info = json.loads(data)
        records = info.get("records", [])
        if records and records[0].get("pmcid"):
            pmcid = records[0]["pmcid"]
            return f"https://www.ncbi.nlm.nih.gov/pmc/articles/{pmcid}/pdf/"
    except:
        pass
    return None

def extract_pmc_pdf_url(article_url):
    """从 PMC 文章页面提取 PDF 链接"""
    data = http_get(article_url, timeout=30)
    if not data:
        return None
    # 查找 PDF 链接: href="pdf/xxx.pdf"
    html = data.decode('utf-8', errors='ignore')
    m = re.search(r'href="(pdf/[^"]+\.pdf)"', html)
    if m:
        base = article_url.rstrip('/')
        return f"{base}/{m.group(1)}"
    # 备用格式: /pmc/articles/PMC1234567/pdf/xxx.pdf
    m = re.search(r'/(pmc/articles/PMC\d+/pdf/[^"]+\.pdf)', html)
    if m:
        return f"https://www.ncbi.nlm.nih.gov{m.group(1)}"
    return None

def normalize_pdf_url(url):
    """将各种 URL 转换为直接 PDF 链接"""
    # 已经是明确的 PDF URL
    if url.endswith('.pdf') or '/pdf/' in url and url.endswith('/'):
        return url

    # PMC article URL (非PDF) -> 抓取页面提取 PDF 链接
    m = re.search(r'ncbi\.nlm\.nih\.gov/pmc/articles/((?:PMC)?\d+)', url)
    if m:
        pmcid = m.group(1)
        if not pmcid.upper().startswith('PMC'):
            pmcid = 'PMC' + pmcid
        article_url = f'https://www.ncbi.nlm.nih.gov/pmc/articles/{pmcid}/'
        pdf_url = extract_pmc_pdf_url(article_url)
        if pdf_url:
            return pdf_url
        # 如果提取失败,尝试旧格式
        return f'https://www.ncbi.nlm.nih.gov/pmc/articles/{pmcid}/pdf/'

    # EuropePMC article URL -> PDF URL
    m = re.search(r'europepmc\.org/article/(?:pmc|med)/(\w+)', url)
    if m:
        return f'https://europepmc.org/articles/{m.group(1)}/pdf'
    return url

def download_pdf(url, filepath):
    if filepath.exists():
        return True, "已存在"

    normalized = normalize_pdf_url(url)
    attempts = [normalized]
    if normalized != url:
        attempts = [normalized, url]

    for attempt_url in attempts:
        data = http_get(attempt_url, timeout=90)
        if not data:
            continue
        if data[:4] == b"%PDF":
            with open(filepath, "wb") as f:
                f.write(data)
            return True, f"{len(data)//1024}KB (PDF)"

    return False, "非PDF内容"

def sanitize_filename(title, doi=""):
    name = title[:80]
    name = re.sub(r'[<>:"/\\|?*]', '', name)
    name = re.sub(r'\s+', ' ', name).strip()
    if doi:
        suffix = doi.split("/")[-1][:20]
        name = f"{name} [{suffix}]"
    return name

def main():
    with open(TITLES_FILE, "r", encoding="utf-8") as f:
        titles = json.load(f)

    print(f"共 {len(titles)} 篇论文待处理")
    print(f"输出目录: {OUTPUT_DIR}")

    results = []
    done_titles = set()
    if RESULTS_FILE.exists():
        with open(RESULTS_FILE, "r", encoding="utf-8") as f:
            results = json.load(f)
        done_titles = {r["title"] for r in results if r.get("downloaded")}
        print(f"已下载 {len(done_titles)} 篇，从断点继续...")

    for i, title in enumerate(titles):
        if title in done_titles:
            continue

        print(f"\n[{i+1}/{len(titles)}] {title[:100]}...")
        result = {"title": title, "downloaded": False}

        try:
            # Step 1: Crossref 获取 DOI
            print("  搜索 Crossref...", end=" ")
            cr = search_crossref(title)
            if cr and cr["doi"]:
                result["doi"] = cr["doi"]
                result["publisher"] = cr.get("publisher", "")
                print(f"DOI: {cr['doi']}")
            else:
                print("未找到")

            doi = result.get("doi")
            oa_urls = []

            # Step 2: Unpaywall 检查 OA
            if doi:
                print(f"  检查 Unpaywall...", end=" ")
                uw = check_unpaywall(doi)
                if uw:
                    result["is_oa"] = uw["is_oa"]
                    result["oa_status"] = uw["oa_status"]
                    print(f"{uw['oa_status']}", end="")
                    if uw.get("pdf_url"):
                        oa_urls.append(uw["pdf_url"])
                        print(f" PDF: {uw['pdf_url'][:80]}")
                    else:
                        print()
                else:
                    print("查询失败")

            # Step 3: 尝试 PMC
            if not oa_urls and doi:
                print(f"  检查 PubMed Central...", end=" ")
                pmc_url = try_pmc(doi)
                if pmc_url:
                    oa_urls.append(pmc_url)
                    print(f"PMC: {pmc_url[:80]}")
                else:
                    print("未找到")

            # Step 4: Semantic Scholar (作为补充)
            if not os.environ.get("SKIP_S2"):
                time.sleep(0.5)  # S2 需要更多间隔
                print("  搜索 Semantic Scholar...", end=" ")
                s2 = search_semanticscholar(title)
                if s2:
                    result["s2_doi"] = s2.get("doi")
                    result["year"] = s2.get("year")
                    if s2.get("oa_url") and s2["oa_url"] not in oa_urls:
                        oa_urls.append(s2["oa_url"])
                        print(f"OA: {s2['oa_url'][:80]}")
                    elif s2.get("oa_url"):
                        print("OA (重复)")
                    else:
                        print("找到但无OA链接")
                else:
                    print("未找到")

            # Step 5: 下载 PDF
            if oa_urls:
                filename = sanitize_filename(title, doi or "")
                filepath = OUTPUT_DIR / f"{filename}.pdf"
                for url in oa_urls:
                    print(f"  尝试下载: {url[:80]}...")
                    success, msg = download_pdf(url, filepath)
                    print(f"  {'[OK]' if success else '[FAIL]'} {msg}")
                    if success:
                        result["downloaded"] = True
                        result["local_file"] = str(filepath)
                        break
                    time.sleep(0.5)
            else:
                print("  [SKIP] 无开放获取版本（付费墙后）")
        except Exception as e:
            print(f"  [ERROR] 处理失败: {e}")
            result["error"] = str(e)

        results.append(result)

        if (i + 1) % 10 == 0:
            with open(RESULTS_FILE, "w", encoding="utf-8") as f:
                json.dump(results, f, ensure_ascii=False, indent=2)
            # 打印中期统计
            dl = sum(1 for r in results if r.get("downloaded"))
            oa = sum(1 for r in results if r.get("is_oa"))
            print(f"\n  >>> 中期统计: {i+1}篇已处理, {oa}篇OA, {dl}篇已下载")

        time.sleep(DELAY)

    with open(RESULTS_FILE, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    downloaded = sum(1 for r in results if r.get("downloaded"))
    oa_available = sum(1 for r in results if r.get("is_oa"))
    print(f"\n===== 完成 =====")
    print(f"总计: {len(results)} 篇")
    print(f"有开放获取版本: {oa_available} 篇")
    print(f"成功下载: {downloaded} 篇")
    print(f"无法下载(付费墙): {len(results) - downloaded} 篇")

if __name__ == "__main__":
    main()
