"""批量下载 - 使用 curl_cffi 绕过 Cloudflare 防护"""
import json, os, re, ssl, time, sys
from pathlib import Path
from curl_cffi import requests

if sys.platform == 'win32':
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except:
        pass

OUTPUT_DIR = Path(r"D:\Claude code\cursor\cursor\first cc (copy)\文献合集（lifecanvas）")
SCAN_FILE = OUTPUT_DIR / "scan_results.json"
RESULTS_FILE = OUTPUT_DIR / "download_results.json"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"

def normalize_pdf_url(url, doi=""):
    """将各种 URL 转换为可直接下载的 PDF 链接"""
    if 'biorxiv.org' in url and doi and doi.startswith('10.1101/'):
        return f'https://www.biorxiv.org/content/{doi}v1.full.pdf'
    if 'medrxiv.org' in url and doi and doi.startswith('10.1101/'):
        return f'https://www.medrxiv.org/content/{doi}v1.full.pdf'
    m = re.search(r'arxiv\.org/abs/(\d+\.\d+)', url)
    if m:
        return f'https://arxiv.org/pdf/{m.group(1)}.pdf'
    if 'researchsquare.com' in url and '.pdf' not in url:
        return url.rstrip('/') + '.pdf'
    return url

def download_pdf(url, filepath, referer=None):
    """使用 curl_cffi 下载 PDF"""
    if filepath.exists():
        return True, f"已存在 ({os.path.getsize(filepath)//1024}KB)"

    if not referer:
        parts = url.split("/")
        referer = "/".join(parts[:3])

    headers = {
        "User-Agent": USER_AGENT,
        "Referer": referer,
        "Accept": "text/html,application/pdf,*/*",
        "Accept-Language": "en-US,en;q=0.9,zh-CN;q=0.8,zh;q=0.7",
    }

    for attempt in range(3):
        try:
            resp = requests.get(url, headers=headers, impersonate="chrome120",
                              timeout=60, allow_redirects=True)
            if resp.status_code == 200 and resp.content[:4] == b"%PDF":
                with open(filepath, "wb") as f:
                    f.write(resp.content)
                return True, f"OK ({len(resp.content)//1024}KB)"
            elif resp.status_code == 200 and len(resp.content) > 500:
                # 非PDF,尝试从 HTML 中找 PDF 链接
                html = resp.text
                pdf_links = re.findall(r'(https?://[^"\'\\s<>]+\.pdf[^"\'\\s<>]*)', html)
                if pdf_links:
                    for plink in pdf_links[:3]:
                        try:
                            resp2 = requests.get(plink, headers=headers, impersonate="chrome120",
                                               timeout=60, allow_redirects=True)
                            if resp2.status_code == 200 and resp2.content[:4] == b"%PDF":
                                with open(filepath, "wb") as f:
                                    f.write(resp2.content)
                                return True, f"OK ({len(resp2.content)//1024}KB, redirected)"
                        except:
                            continue
                return False, f"非PDF HTML ({len(resp.content)}B)"
            else:
                return False, f"HTTP {resp.status_code}"
        except Exception as e:
            if attempt == 2:
                return False, f"下载失败: {e}"
            time.sleep(3 * (attempt + 1))

    return False, "未知错误"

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

    downloadable = []
    for r in papers:
        url = r.get("best_pdf_url")
        if url and "ncbi.nlm.nih.gov" not in url and "europepmc" not in url.lower():
            doi = r.get("doi", "")
            r["download_url"] = normalize_pdf_url(url, doi)
            downloadable.append(r)

    print(f"共 {len(downloadable)} 篇可下载")
    print(f"输出目录: {OUTPUT_DIR}")

    results = []
    done_titles = set()
    if RESULTS_FILE.exists():
        with open(RESULTS_FILE, "r", encoding="utf-8") as f:
            results = json.load(f)
        done_titles = {r["title"] for r in results if r.get("downloaded")}

    success_count = sum(1 for r in results if r.get("downloaded"))
    pending = len(downloadable) - sum(1 for r in done_titles if r in {p["title"] for p in downloadable})
    print(f"已下载: {success_count} 篇, 待下载: {pending} 篇\n")

    for i, paper in enumerate(downloadable):
        title = paper["title"]
        if title in done_titles:
            continue

        doi = paper.get("doi", "")
        pdf_url = paper.get("download_url", paper.get("best_pdf_url", ""))
        oa_status = paper.get("oa_status", "?")
        publisher = paper.get("publisher", "")

        print(f"[{i+1}/{len(downloadable)}] {title[:90]}...")
        print(f"  来源: {oa_status} | {publisher[:40]} | {pdf_url[:100]}")

        filename = sanitize_filename(title, doi)
        filepath = OUTPUT_DIR / f"{filename}.pdf"

        success, msg = download_pdf(pdf_url, filepath)
        status = "[OK]" if success else "[FAIL]"
        print(f"  {status} {msg}")

        result = {
            "title": title, "doi": doi, "oa_status": oa_status,
            "downloaded": success,
            "local_file": str(filepath) if success else None,
            "source_url": pdf_url,
        }
        results.append(result)

        if (i + 1) % 10 == 0:
            with open(RESULTS_FILE, "w", encoding="utf-8") as f:
                json.dump(results, f, ensure_ascii=False, indent=2)
            dl = sum(1 for r in results if r.get("downloaded"))
            print(f"\n>>> 中期: {i+1}篇处理, {dl}篇成功\n")

        time.sleep(2)  # 礼貌间隔

    with open(RESULTS_FILE, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    dl = sum(1 for r in results if r.get("downloaded"))
    print(f"\n===== 完成 =====")
    print(f"总计: {len(results)} 篇, 成功: {dl} 篇, 失败: {len(results) - dl} 篇")

if __name__ == "__main__":
    main()
