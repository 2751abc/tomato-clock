"""用 Playwright 浏览器自动化下载被 Cloudflare 封锁的论文"""
import json, os, re, time, sys, glob, asyncio
from pathlib import Path
from playwright.async_api import async_playwright

if sys.platform == 'win32':
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except:
        pass

OUTPUT_DIR = Path(r"D:\Claude code\cursor\cursor\first cc (copy)\文献合集（lifecanvas）")
SCAN_FILE = OUTPUT_DIR / "scan_results.json"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"

def get_downloaded():
    """获取已下载的论文标题（从PDF文件名）"""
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

async def download_with_playwright(page, paper, filepath):
    """用 Playwright 从各种来源下载 PDF"""
    title = paper["title"]
    doi = paper.get("doi", "")
    orig_url = paper.get("best_pdf_url", "")
    publisher = paper.get("publisher", "")

    urls_to_try = []

    # 1. 原始 URL
    if orig_url and "ncbi.nlm.nih.gov" not in orig_url:
        urls_to_try.append(("原始URL", orig_url))

    # 2. Nature/Springer
    if any(x in publisher.lower() for x in ['nature', 'springer']) and doi:
        urls_to_try.append(("Nature", f"https://www.nature.com/articles/{doi}.pdf"))
        urls_to_try.append(("Nature/epdf", f"https://www.nature.com/articles/{doi}.epdf"))
        urls_to_try.append(("Nature/pdf", f"https://www.nature.com/articles/{doi}/pdf"))

    # 3. Wiley
    if "wiley" in publisher.lower() and doi:
        urls_to_try.append(("Wiley", f"https://onlinelibrary.wiley.com/doi/pdf/{doi}"))
        urls_to_try.append(("Wiley/direct", f"https://onlinelibrary.wiley.com/doi/pdfdirect/{doi}"))

    # 4. Science/AAAS
    if "american association" in publisher.lower() and doi:
        urls_to_try.append(("Science", f"https://www.science.org/doi/pdf/{doi}"))

    # 5. OUP
    if "oxford" in publisher.lower() and doi:
        urls_to_try.append(("OUP", f"https://academic.oup.com/view-large/{doi}"))

    # 6. RUPress
    if "rockefeller" in publisher.lower() and doi:
        urls_to_try.append(("RUPress", f"https://rupress.org/view-large/{doi}"))

    # 7. MDPI
    if "mdpi" in publisher.lower():
        if orig_url:
            urls_to_try.append(("MDPI", orig_url + "?download"))

    # 8. bioRxiv
    if doi and doi.startswith("10.1101/"):
        clean_doi = re.sub(r'v\d+$', '', doi)
        urls_to_try.append(("bioRxiv", f"https://www.biorxiv.org/content/{clean_doi}v1.full.pdf"))

    for label, url in urls_to_try:
        if filepath.exists():
            return True, "已存在"

        print(f"    [{label}] {url[:100]}")
        try:
            response = await page.goto(url, wait_until="commit", timeout=45000)

            # 检查是否直接返回PDF
            content_type = response.headers.get('content-type', '')
            if 'application/pdf' in content_type:
                body = await response.body()
                if body[:4] == b'%PDF':
                    with open(filepath, "wb") as f:
                        f.write(body)
                    return True, f"OK ({len(body)//1024}KB)"

            # 检查页面中是否有PDF链接
            await page.wait_for_timeout(2000)

            # 查找PDF下载链接
            pdf_links = await page.evaluate("""() => {
                const links = [];
                document.querySelectorAll('a').forEach(a => {
                    const href = a.href || '';
                    if (href.endsWith('.pdf') || href.includes('/pdf/') || href.includes('download')) {
                        links.push({href: a.href, text: a.textContent.trim()});
                    }
                });
                return links.slice(0, 5);
            }""")

            for pl in pdf_links:
                print(f"      找到PDF链接: {pl['href'][:100]}")
                try:
                    response2 = await page.goto(pl['href'], wait_until="commit", timeout=30000)
                    body2 = await response2.body()
                    if body2[:4] == b'%PDF':
                        with open(filepath, "wb") as f:
                            f.write(body2)
                        return True, f"OK ({len(body2)//1024}KB, via link)"
                except:
                    continue

            # 等待可能的重定向
            await page.wait_for_timeout(1500)

        except Exception as e:
            print(f"      错误: {str(e)[:80]}")
            continue

    return False, "所有URL均失败"

async def main():
    with open(SCAN_FILE, "r", encoding="utf-8") as f:
        papers = json.load(f)

    downloaded = get_downloaded()

    # 筛选目标：OA 且未下载，且涉及被封锁的出版商
    blocked_publishers = ['wiley', 'oxford', 'american association', 'rockefeller',
                         'mdpi', 'springer', 'nature', 'h1 connect',
                         'endocrine society', 'sage']

    targets = []
    for p in papers:
        title_short = p['title'][:70].lower()
        if title_short in downloaded:
            found = False
            for dt in downloaded:
                if title_short in dt or dt in title_short:
                    found = True
                    break
            if found:
                continue

        if p.get('oa_status') == 'closed':
            continue

        publisher = (p.get('publisher') or '').lower()
        if any(bp in publisher for bp in blocked_publishers):
            targets.append(p)

    print(f"Playwright 目标: {len(targets)} 篇\n")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent=UA,
            accept_downloads=True,
            viewport={"width": 1920, "height": 1080}
        )
        page = await context.new_page()

        success = 0
        for i, paper in enumerate(targets):
            title = paper["title"]
            doi = paper.get("doi", "")
            publisher = paper.get("publisher", "")
            status = paper.get("oa_status", "?")

            print(f"[{i+1}/{len(targets)}] {title[:80]}...")
            print(f"  [{status}] {publisher[:50]}")

            filename = sanitize_filename(title, doi)
            filepath = OUTPUT_DIR / f"{filename}.pdf"

            ok, msg = await download_with_playwright(page, paper, filepath)
            if ok:
                print(f"  [OK] {msg}")
                success += 1
            else:
                print(f"  [FAIL] {msg}")

            if (i+1) % 5 == 0:
                print(f"\n>>> 已处理: {i+1}/{len(targets)}, 成功: {success}\n")

            await asyncio.sleep(1.5)

        await browser.close()

    print(f"\n===== Playwright 完成: {success}/{len(targets)} =====")

if __name__ == "__main__":
    asyncio.run(main())
