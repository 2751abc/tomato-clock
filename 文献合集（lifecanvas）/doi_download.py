"""从 DOI 构造 PDF URL 并尝试下载剩余论文"""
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

def get_downloaded():
    pdfs = {os.path.basename(f).replace('.pdf','').split(' [')[0][:60].lower()
            for f in glob.glob(str(OUTPUT_DIR) + '\\*.pdf')}
    return pdfs

def build_pdf_urls(paper):
    """根据 DOI 和出版商构造可能的 PDF URL"""
    doi = paper.get("doi", "")
    publisher = paper.get("publisher", "")
    urls = []

    if not doi:
        return urls

    # Nature 系列
    if any(x in publisher.lower() for x in ['nature', 'springer nature']):
        urls.append(f"https://www.nature.com/articles/{doi}.pdf")
        urls.append(f"https://www.nature.com/articles/{doi}/pdf")
        urls.append(f"https://www.nature.com/articles/{doi}.epdf")
    # Springer
    elif "springer" in publisher.lower():
        urls.append(f"https://link.springer.com/content/pdf/{doi}.pdf")
        urls.append(f"https://link.springer.com/content/pdf/{doi}")
    # Elsevier / Cell
    elif any(x in publisher.lower() for x in ['elsevier', 'cell press']):
        urls.append(f"https://www.cell.com/article/{doi}/pdf")
    # AAAS / Science
    elif "american association" in publisher.lower():
        urls.append(f"https://www.science.org/doi/pdf/{doi}")
    # Wiley
    elif "wiley" in publisher.lower():
        urls.append(f"https://onlinelibrary.wiley.com/doi/pdf/{doi}")
    # OUP
    elif "oxford" in publisher.lower():
        urls.append(f"https://academic.oup.com/view-large/{doi}")
    # eLife
    elif "elife" in publisher.lower():
        clean_doi = re.sub(r'\.sa\d+$', '', doi)
        urls.append(f"https://elifesciences.org/articles/{clean_doi.split('/')[-1]}/pdf")
    # bioRxiv / openRxiv
    if doi.startswith("10.1101/"):
        clean_doi = re.sub(r'v\d+$', '', doi)
        urls.append(f"https://www.biorxiv.org/content/{doi}v1.full.pdf")
        if doi != clean_doi:
            urls.append(f"https://www.biorxiv.org/content/{clean_doi}v1.full.pdf")
    # PNAS
    if "national academy" in publisher.lower():
        urls.append(f"https://www.pnas.org/doi/pdf/{doi}")

    return urls

def try_download(url, filepath, ref=None):
    """尝试下载PDF,成功返回True"""
    if filepath.exists():
        return True

    if not ref:
        ref = "/".join(url.split("/")[:3])

    headers = {
        "User-Agent": UA, "Referer": ref,
        "Accept": "text/html,application/pdf,*/*",
        "Accept-Language": "en-US,en;q=0.9",
    }

    for attempt in range(2):
        try:
            resp = requests.get(url, headers=headers, impersonate="chrome120",
                              timeout=60, allow_redirects=True, max_redirects=8)
            if resp.content[:4] == b"%PDF" and resp.status_code == 200:
                with open(filepath, "wb") as f:
                    f.write(resp.content)
                return True

            # HTML, 尝试提取 PDF 链接
            if resp.status_code == 200 and len(resp.content) > 100:
                html = resp.text
                pdfs = re.findall(r'(?:href|src)=["\']([^"\']*\.pdf[^"\'\s]*)["\']', html)
                for pl in pdfs[:3]:
                    if pl.startswith('/'):
                        pl = "/".join(url.split("/")[:3]) + pl
                    if not pl.startswith('http'):
                        continue
                    try:
                        r2 = requests.get(pl, headers=headers, impersonate="chrome120",
                                         timeout=60, allow_redirects=True, max_redirects=8)
                        if r2.content[:4] == b"%PDF":
                            with open(filepath, "wb") as f:
                                f.write(r2.content)
                            return True
                    except:
                        continue
        except:
            if attempt == 1:
                return False
            time.sleep(2)
    return False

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

    downloaded_set = get_downloaded()
    print(f"已下载 {len(downloaded_set)} 篇")

    targets = []
    for r in papers:
        title_short = r['title'][:60].lower()
        if title_short in downloaded_set:
            continue
        # 二次匹配
        found = False
        doi_suf = r.get('doi','').split('/')[-1][:15].lower()
        for df in downloaded_set:
            if title_short in df or df in title_short or (doi_suf and doi_suf in df):
                found = True
                break
        if found:
            continue
        if r.get('oa_status') == 'closed':
            continue
        targets.append(r)

    print(f"待处理: {len(targets)} 篇\n")

    success = 0
    for i, paper in enumerate(targets):
        title = paper["title"]
        doi = paper.get("doi", "")
        status = paper.get("oa_status", "?")
        filename = sanitize_filename(title, doi)
        filepath = OUTPUT_DIR / f"{filename}.pdf"

        if filepath.exists():
            success += 1
            continue

        urls = build_pdf_urls(paper)
        # 添加原始URL
        orig = paper.get("best_pdf_url")
        if orig and "ncbi.nlm.nih.gov" not in orig:
            urls.insert(0, orig)

        downloaded = False
        for url in urls[:5]:
            if try_download(url, filepath):
                print(f"[{i+1}/{len(targets)}] OK {title[:70]}...")
                success += 1
                downloaded = True
                break
                time.sleep(0.5)

        if not downloaded and (i+1) % 20 == 0:
            print(f"[{i+1}/{len(targets)}] 已处理, 成功 {success}")

        time.sleep(1)

    print(f"\n===== 完成: 本次成功 {success}/{len(targets)} =====")

if __name__ == "__main__":
    main()
