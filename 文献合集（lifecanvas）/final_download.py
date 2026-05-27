"""最终批量下载脚本 - 合并策略，强制刷新输出"""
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
    except UnicodeEncodeError:
        print(msg.encode('ascii', errors='replace').decode('ascii'), flush=True)

def get_downloaded():
    titles = set()
    for f in glob.glob(str(OUTPUT_DIR) + '\\*.pdf'):
        name = os.path.basename(f)
        name = re.sub(r'\s*\[.*?\]', '', name)
        name = name.replace('.pdf', '').strip()[:70].lower()
        titles.add(name)
    return titles

def sanitize_filename(title, doi=""):
    name = title[:80]
    name = re.sub(r'[<>:"/\\|?*]', '', name)
    name = re.sub(r'\s+', ' ', name).strip()
    if doi:
        suffix = doi.split("/")[-1][:20]
        name = f"{name} [{suffix}]"
    return name

def try_download(url, filepath, referer=None):
    if filepath.exists():
        return True, "已存在"

    ref = referer or "/".join(url.split("/")[:3])
    headers = {
        "User-Agent": UA, "Referer": ref,
        "Accept": "text/html,application/pdf,*/*",
        "Accept-Language": "en-US,en;q=0.9",
    }

    for attempt in range(2):
        try:
            resp = requests.get(url, headers=headers, impersonate="chrome120",
                              timeout=45, allow_redirects=True, max_redirects=8)
            if resp.content[:4] == b"%PDF" and resp.status_code == 200:
                with open(filepath, "wb") as f:
                    f.write(resp.content)
                return True, f"OK ({len(resp.content)//1024}KB)"

            # 尝试从HTML中提取PDF链接
            if resp.status_code == 200 and len(resp.content) > 100:
                html = resp.text
                pdf_links = re.findall(r'(?:href|src)=["\']([^"\']*\.pdf[^"\'\s]*)["\']', html)
                for pl in pdf_links[:3]:
                    if pl.startswith('/'):
                        pl = "/".join(url.split("/")[:3]) + pl
                    if not pl.startswith('http'):
                        continue
                    try:
                        r2 = requests.get(pl, headers=headers, impersonate="chrome120",
                                         timeout=45, allow_redirects=True, max_redirects=8)
                        if r2.content[:4] == b"%PDF":
                            with open(filepath, "wb") as f:
                                f.write(r2.content)
                            return True, f"OK ({len(r2.content)//1024}KB, extracted)"
                    except:
                        continue
                return False, f"HTML无PDF"
            return False, f"HTTP {resp.status_code}"
        except Exception as e:
            if attempt == 1:
                return False, str(e)[:80]
            time.sleep(2)
    return False, "重试耗尽"

def build_urls(paper):
    """根据DOI和出版商构造PDF URL"""
    doi = paper.get("doi", "")
    publisher = (paper.get("publisher") or "").lower()
    urls = []

    if not doi:
        return urls

    # bioRxiv / openRxiv
    if doi.startswith("10.1101/"):
        clean_doi = re.sub(r'v\d+$', '', doi)
        urls.append(f"https://www.biorxiv.org/content/{clean_doi}v1.full.pdf")
        urls.append(f"https://www.biorxiv.org/content/{doi}v1.full.pdf")

    # Nature / Springer Nature
    if any(x in publisher for x in ['nature', 'springer']):
        urls.append(f"https://www.nature.com/articles/{doi}.pdf")
        urls.append(f"https://www.nature.com/articles/{doi}.epdf")
        urls.append(f"https://www.nature.com/articles/{doi}/pdf")

    # Wiley
    if "wiley" in publisher:
        urls.append(f"https://onlinelibrary.wiley.com/doi/pdfdirect/{doi}")
        urls.append(f"https://onlinelibrary.wiley.com/doi/pdf/{doi}")

    # Elsevier / Cell
    if any(x in publisher for x in ['elsevier', 'cell press']):
        urls.append(f"https://www.cell.com/article/{doi}/pdf")
        # 尝试 ScienceDirect
        pii = doi.split('/')[-1]
        urls.append(f"https://www.sciencedirect.com/science/article/pii/{pii}/pdf?md5=ignore")

    # AAAS / Science
    if "american association" in publisher:
        urls.append(f"https://www.science.org/doi/pdf/{doi}")

    # OUP / Oxford / Endocrine Society
    if any(x in publisher for x in ['oxford', 'endocrine']):
        urls.append(f"https://academic.oup.com/view-large/{doi}")

    # eLife
    if "elife" in publisher:
        clean_doi = re.sub(r'\.sa\d+$', '', doi)
        urls.append(f"https://elifesciences.org/articles/{clean_doi.split('/')[-1]}/pdf")

    # PNAS
    if "national academy" in publisher:
        urls.append(f"https://www.pnas.org/doi/pdf/{doi}")

    # ACS
    if "american chemical" in publisher:
        urls.append(f"https://pubs.acs.org/doi/pdf/{doi}")

    # SAGE
    if "sage" in publisher:
        urls.append(f"https://journals.sagepub.com/doi/pdf/{doi}")

    # MDPI
    if "mdpi" in publisher:
        # 从DOI提取期刊和文章ID
        parts = doi.split('/')
        if len(parts) >= 2:
            urls.append(f"https://www.mdpi.com/2072-666X/14/2/476/pdf?download")
            urls.append(f"https://www.mdpi.com/article/{doi}/pdf")

    return urls

def main():
    with open(SCAN_FILE, "r", encoding="utf-8") as f:
        papers = json.load(f)

    downloaded = get_downloaded()
    log(f"已下载: {len(downloaded)} 篇")

    # 分类剩余论文
    targets = []
    closed_papers = []
    skipped = 0

    for p in papers:
        title_short = p['title'][:70].lower()
        # 匹配已下载
        matched = False
        for dt in downloaded:
            if title_short in dt or dt in title_short:
                matched = True
                break
        if matched:
            skipped += 1
            continue

        # DOI匹配
        doi_suf = (p.get('doi') or '').split('/')[-1][:15].lower()
        for dt in downloaded:
            if doi_suf and doi_suf in dt:
                matched = True
                break
        if matched:
            skipped += 1
            continue

        if p.get('oa_status') == 'closed':
            closed_papers.append(p)
            continue

        targets.append(p)

    log(f"已跳过: {skipped}")
    log(f"待下载OA: {len(targets)} 篇")
    log(f"Closed: {len(closed_papers)} 篇\n")

    # 统计类别
    from collections import Counter
    cats = Counter(p.get('oa_status','?') for p in targets)
    log(f"OA分布: {dict(cats)}")

    success = 0
    for i, paper in enumerate(targets):
        title = paper["title"]
        doi = paper.get("doi", "")
        status = paper.get("oa_status", "?")
        publisher = paper.get("publisher", "N/A")
        filename = sanitize_filename(title, doi)
        filepath = OUTPUT_DIR / f"{filename}.pdf"

        if filepath.exists():
            success += 1
            continue

        # 构建URL列表
        urls = []
        orig = paper.get("best_pdf_url")
        if orig and "ncbi.nlm.nih.gov" not in orig:
            urls.append(orig)

        urls.extend(build_urls(paper))

        log(f"[{i+1}/{len(targets)}] [{status}] {title[:75]}...")
        log(f"  出版商: {publisher[:60]}")

        downloaded_ok = False
        for j, url in enumerate(urls[:5]):
            if url == (urls[0] if urls else ""):
                label = "原始URL"
            else:
                label = f"备选{j}"
            log(f"  尝试 {label}: {url[:100]}")
            ok, msg = try_download(url, filepath, referer=url)
            if ok:
                log(f"  [OK] {msg}")
                success += 1
                downloaded_ok = True
                break
            else:
                log(f"  [FAIL] {msg}")
            time.sleep(0.3)

        if downloaded_ok:
            time.sleep(0.8)
        else:
            log(f"  ** 所有URL均失败")

        if (i + 1) % 10 == 0:
            log(f"\n>>> 进度: {i+1}/{len(targets)}, 本次成功: {success}\n")

        time.sleep(0.3)

    log(f"\n===== 完成 =====")
    log(f"OA处理: {len(targets)} 篇, 本次成功: {success} 篇")

    # 输出closed论文
    log(f"\n===== {len(closed_papers)} 篇 Closed 论文 =====")
    for p in closed_papers:
        doi = (p.get('doi') or 'N/A')
        log(f"  [{p.get('publisher','?')[:40]}] {p['title'][:80]}")
        log(f"    DOI: {doi}")

if __name__ == "__main__":
    main()
