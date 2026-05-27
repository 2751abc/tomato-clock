"""重试剩余未下载论文 - 多策略下载"""
import json, os, re, time, sys, glob
from pathlib import Path
from curl_cffi import requests
from urllib.parse import urlparse, quote

if sys.platform == 'win32':
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except:
        pass

OUTPUT_DIR = Path(r"D:\Claude code\cursor\cursor\first cc (copy)\文献合集（lifecanvas）")
SCAN_FILE = OUTPUT_DIR / "scan_results.json"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"

def get_downloaded_titles():
    """从已有PDF文件名推断已下载的论文标题"""
    pdf_dir = str(OUTPUT_DIR)
    titles = set()
    for f in glob.glob(pdf_dir + '\\*.pdf'):
        name = os.path.basename(f)
        name = re.sub(r'\s*\[.*?\]', '', name)
        name = name.replace('.pdf', '').strip()[:70].lower()
        titles.add(name)
    return titles

def http_download(url, filepath, referer=None, max_redirects=10):
    """下载PDF,支持多URL尝试"""
    if filepath.exists():
        return True, f"已存在 ({os.path.getsize(filepath)//1024}KB)"

    if not referer:
        ref = "/".join(url.split("/")[:3])
    else:
        ref = referer

    headers = {
        "User-Agent": UA, "Referer": ref,
        "Accept": "text/html,application/pdf,*/*",
        "Accept-Language": "en-US,en;q=0.9",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "same-origin",
    }

    for attempt in range(3):
        try:
            resp = requests.get(url, headers=headers, impersonate="chrome120",
                              timeout=60, allow_redirects=True,
                              max_redirects=max_redirects)
            if resp.content[:4] == b"%PDF" and resp.status_code == 200:
                with open(filepath, "wb") as f:
                    f.write(resp.content)
                return True, f"OK ({len(resp.content)//1024}KB)"

            # 可能是HTML,尝试提取PDF链接
            if resp.status_code == 200 and len(resp.content) > 100:
                html = resp.text
                pdf_links = re.findall(r'href=["\'](https?://[^"\']+\.pdf[^"\']*)["\']', html)
                pdf_links += re.findall(r'href=["\'](/[^"\']+\.pdf[^"\']*)["\']', html)
                for pl in pdf_links[:3]:
                    if pl.startswith('/'):
                        base = "/".join(url.split("/")[:3])
                        pl = base + pl
                    try:
                        r2 = requests.get(pl, headers=headers, impersonate="chrome120",
                                         timeout=60, allow_redirects=True, max_redirects=max_redirects)
                        if r2.content[:4] == b"%PDF" and r2.status_code == 200:
                            with open(filepath, "wb") as f:
                                f.write(r2.content)
                            return True, f"OK ({len(r2.content)//1024}KB, extracted)"
                    except:
                        continue
                return False, f"HTML无PDF ({len(resp.content)}B)"
            else:
                return False, f"HTTP {resp.status_code}"
        except Exception as e:
            if attempt == 2:
                return False, str(e)[:100]
            time.sleep(3)

def construct_alternative_urls(paper):
    """为论文构造备选PDF URL"""
    urls = []
    doi = paper.get("doi", "")
    url = paper.get("best_pdf_url") or ""
    publisher = paper.get("publisher", "")

    # Nature: 尝试多种格式
    if "nature.com" in url:
        if doi:
            urls.append(f"https://www.nature.com/articles/{doi}.pdf?pdf=button")
            urls.append(f"https://www.nature.com/articles/{doi}/pdf")
    # Springer/Link: 使用 content/pdf 格式
    if "springer.com" in url and doi:
        urls.append(f"https://link.springer.com/content/pdf/{doi}.pdf")
    # Cell: 使用 showPdf
    if "cell.com" in url and "/pdf" in url:
        # 从URL提取pii
        m = re.search(r'pii=(S\d+)', url)
        if m:
            urls.append(f"https://www.cell.com/action/showPdf?pii={m.group(1)}")
    # Science: 尝试不同路径
    if "science.org" in url and doi:
        urls.append(f"https://www.science.org/doi/pdf/{doi}")
    # OUP: 尝试不同格式
    if "oup.com" in url and doi:
        urls.append(f"https://academic.oup.com/view-large/{doi}")
    # MDPI
    if "mdpi.com" in url:
        urls.append(url.replace('/pdf', '/pdf?download'))
    # Lancet
    if "lancet.com" in url:
        urls.append(url.replace('/article/', '/pdfarticle/'))
    # bioRxiv - 使用DOI构造
    if "biorxiv.org" in url and doi and doi.startswith("10.1101/"):
        urls.append(f"https://www.biorxiv.org/content/{doi}v1.full.pdf")
        urls.append(f"https://www.biorxiv.org/content/{doi}v2.full.pdf")
    # DSpace/MIT
    if "dspace.mit.edu" in url:
        urls.append(url.replace('/bitstream/', '/download/'))

    return urls

def search_s2_for_oa(title, doi=""):
    """通过 Semantic Scholar API 搜索 OA PDF"""
    query = quote(title[:200])
    url = f"https://api.semanticscholar.org/graph/v1/paper/search?query={query}&limit=3&fields=title,externalIds,openAccessPdf"
    try:
        resp = requests.get(url, headers={"User-Agent": UA}, impersonate="chrome120", timeout=15)
        data = resp.json()
        for paper in data.get("data", []):
            oa = paper.get("openAccessPdf")
            if oa and oa.get("url"):
                ext_doi = (paper.get("externalIds") or {}).get("DOI", "")
                # 确认DOI匹配
                if not doi or not ext_doi or doi.lower() == ext_doi.lower():
                    return oa["url"]
    except:
        pass
    return None

def sanitize_filename(title, doi=""):
    name = title[:80]
    name = re.sub(r'[<>:"/\\|?*]', '', name)
    name = re.sub(r'\s+', ' ', name).strip()
    if doi:
        suffix = doi.split("/")[-1][:20]
        name = f"{name} [{suffix}]"
    return name

def main():
    with open(SCAN_FILE, "r", encoding="utf-8") as f:
        papers = json.load(f)

    downloaded = get_downloaded_titles()

    # 筛选未下载且有希望的论文
    targets = []
    for r in papers:
        title_short = r['title'][:70].lower()
        if title_short in downloaded:
            # 二次验证
            found = False
            for dt in downloaded:
                if title_short in dt or dt in title_short:
                    found = True
                    break
            if found:
                continue

        status = r.get('oa_status', 'unknown')
        if status == 'closed':
            continue  # 跳过付费墙

        targets.append(r)

    print(f"待处理: {len(targets)} 篇\n")

    results = []
    for i, paper in enumerate(targets):
        title = paper["title"]
        doi = paper.get("doi", "")
        orig_url = paper.get("best_pdf_url", "")
        status = paper.get("oa_status", "?")

        print(f"[{i+1}/{len(targets)}] {title[:90]}...")
        print(f"  [{status}] DOI={doi[:50]}")

        filename = sanitize_filename(title, doi)
        filepath = OUTPUT_DIR / f"{filename}.pdf"

        success, msg = False, "未尝试"

        # 策略1: 尝试原始PDF URL
        if orig_url and "ncbi.nlm.nih.gov" not in orig_url:
            print(f"  策略1-原始URL: {orig_url[:100]}")
            success, msg = http_download(orig_url, filepath)
            if success:
                print(f"  [OK] {msg}")
                results.append({"title": title, "downloaded": True, "local_file": str(filepath), "method": "direct"})
                time.sleep(1.5)
                continue
            else:
                print(f"  [FAIL] {msg}")

        # 策略2: 构造备选URL
        alt_urls = construct_alternative_urls(paper)
        if alt_urls:
            for j, alt_url in enumerate(alt_urls[:3]):
                if alt_url == orig_url:
                    continue
                print(f"  策略2-备选{j+1}: {alt_url[:100]}")
                success, msg = http_download(alt_url, filepath)
                if success:
                    print(f"  [OK] {msg}")
                    results.append({"title": title, "downloaded": True, "local_file": str(filepath), "method": f"alt_url_{j}"})
                    break
                else:
                    print(f"  [FAIL] {msg}")
                time.sleep(0.5)
            if success:
                time.sleep(1.5)
                continue

        # 策略3: Semantic Scholar 搜索OA PDF
        print(f"  策略3-Semantic Scholar...", end=" ")
        s2_url = search_s2_for_oa(title, doi)
        if s2_url:
            print(f"{s2_url[:100]}")
            success, msg = http_download(s2_url, filepath)
            if success:
                print(f"  [OK] {msg}")
                results.append({"title": title, "downloaded": True, "local_file": str(filepath), "method": "s2"})
                time.sleep(1.5)
                continue
            else:
                print(f"  [FAIL] {msg}")
        else:
            print("未找到")

        results.append({"title": title, "downloaded": False, "doi": doi, "oa_status": status})

        if (i + 1) % 10 == 0:
            dl = sum(1 for r in results if r.get("downloaded"))
            print(f"\n>>> 已处理 {i+1}/{len(targets)}, 本次成功 {dl}\n")

        time.sleep(2)

    dl = sum(1 for r in results if r.get("downloaded"))
    print(f"\n===== 完成 =====")
    print(f"处理: {len(results)} 篇, 本次成功: {dl} 篇, 仍失败: {len(results)-dl} 篇")

if __name__ == "__main__":
    main()
