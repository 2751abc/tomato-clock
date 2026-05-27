"""下载所有 openRxiv/bioRxiv 论文（包括新 DOI 前缀 10.64898）"""
import json, os, re, time, sys, glob
from pathlib import Path
from curl_cffi import requests

if sys.platform == 'win32':
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except:
        pass

OUTPUT_DIR = Path(r"D:\Claude code\cursor\cursor\first cc (copy)\文献合集（lifecanvas）")
SCAN_FILE = OUTPUT_DIR / "scan_results.json"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"

def log(msg):
    try:
        print(msg, flush=True)
    except:
        print(msg.encode('ascii', errors='replace').decode('ascii'), flush=True)

def try_download(url, filepath):
    if filepath.exists():
        return True, "已存在"

    headers = {
        "User-Agent": UA,
        "Referer": "https://www.biorxiv.org/",
        "Accept": "text/html,application/pdf,*/*",
        "Accept-Language": "en-US,en;q=0.9",
    }

    for attempt in range(3):
        try:
            resp = requests.get(url, headers=headers, impersonate="chrome120",
                              timeout=60, allow_redirects=True, max_redirects=8)
            if resp.content[:4] == b"%PDF" and resp.status_code == 200:
                with open(filepath, "wb") as f:
                    f.write(resp.content)
                return True, f"OK ({len(resp.content)//1024}KB)"

            if b"Just a moment" in resp.content[:500]:
                return False, "Cloudflare挑战"

            if resp.status_code == 200 and len(resp.content) > 100:
                html = resp.text
                pdf_links = re.findall(r'href=["\']([^"\']+\.pdf[^"\']*)["\']', html)
                for pl in pdf_links[:3]:
                    if pl.startswith('/'):
                        pl = "https://www.biorxiv.org" + pl
                    try:
                        r2 = requests.get(pl, headers=headers, impersonate="chrome120",
                                         timeout=60, allow_redirects=True, max_redirects=8)
                        if r2.content[:4] == b"%PDF":
                            with open(filepath, "wb") as f:
                                f.write(r2.content)
                            return True, f"OK ({len(r2.content)//1024}KB, extracted)"
                    except:
                        continue
                return False, f"HTML无PDF ({len(resp.content)}B)"
            return False, f"HTTP {resp.status_code}"
        except Exception as e:
            if attempt == 2:
                return False, str(e)[:80]
            time.sleep(3)
    return False

def main():
    with open(SCAN_FILE, "r", encoding="utf-8") as f:
        papers = json.load(f)

    # 筛选 openRxiv/bioRxiv 未下载论文
    targets = []
    for p in papers:
        pub = (p.get('publisher') or '').lower()
        if 'openrxiv' not in pub and 'biorxiv' not in pub:
            continue

        doi = p.get('doi', '')
        if not doi:
            continue

        # 跳过已存在的文件
        skip = False
        for fp in glob.glob(str(OUTPUT_DIR) + '\\*.pdf'):
            fn = os.path.basename(fp).lower()
            doi_suf = doi.split('/')[-1][:15].lower()
            title_suf = p['title'][:60].lower()
            if doi_suf in fn or title_suf in fn:
                skip = True
                break
        if skip:
            continue

        targets.append(p)

    log(f"bioRxiv/openRxiv 待下载: {len(targets)} 篇\n")

    success = 0
    for i, paper in enumerate(targets):
        doi = paper.get('doi', '')
        title = paper['title']
        publisher = paper.get('publisher', 'N/A')

        # 构造 bioRxiv URL
        clean_doi = re.sub(r'v\d+$', '', doi)
        urls = [
            f"https://www.biorxiv.org/content/{clean_doi}v1.full.pdf",
            f"https://www.biorxiv.org/content/{doi}v1.full.pdf",
        ]

        # 文件名
        safe_name = re.sub(r'[<>:"/\\|?*]', '', title[:80])
        safe_name = re.sub(r'\s+', ' ', safe_name).strip()
        suffix = doi.split('/')[-1][:20]
        filename = f"{safe_name} [{suffix}].pdf"
        filepath = OUTPUT_DIR / filename

        log(f"[{i+1}/{len(targets)}] {title[:75]}...")
        log(f"  DOI: {doi}")

        ok = False
        for url in urls:
            log(f"  尝试: {url[:100]}")
            ok, msg = try_download(url, filepath)
            log(f"  {'[OK]' if ok else '[FAIL]'} {msg}")
            if ok:
                success += 1
                break
            time.sleep(0.5)

        if not ok:
            log(f"  ** 失败")

        if (i + 1) % 5 == 0:
            log(f"\n>>> {i+1}/{len(targets)}, 成功: {success}\n")

        time.sleep(1)

    log(f"\n===== bioRxiv完成: {success}/{len(targets)} =====")

if __name__ == "__main__":
    main()
