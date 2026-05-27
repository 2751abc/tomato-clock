"""用 Playwright 下载被 Cloudflare 封锁的 15 篇论文"""
import json, os, re, time, sys, glob, asyncio
from pathlib import Path
from playwright.async_api import async_playwright

OUTPUT_DIR = Path(r"D:\Claude code\cursor\cursor\first cc (copy)\文献合集（lifecanvas）")
SCAN_FILE = OUTPUT_DIR / "scan_results.json"

def log(msg):
    try:
        print(msg, flush=True)
    except:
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

async def try_page_download(page, url, filepath, context):
    """Navigate to page and try to download PDF"""
    if filepath.exists():
        return True

    log(f"    导航: {url[:100]}")

    try:
        # 尝试直接访问
        response = await page.goto(url, wait_until="commit", timeout=30000)

        # 检查是否直接返回PDF
        content_type = response.headers.get('content-type', '').lower()
        if 'application/pdf' in content_type or 'application/octet-stream' in content_type:
            body = await response.body()
            if body[:4] == b'%PDF':
                with open(filepath, "wb") as f:
                    f.write(body)
                return True

        # 等待页面加载
        await asyncio.sleep(3)

        # 查找PDF下载链接/按钮
        pdf_found = await page.evaluate("""() => {
            const links = [];
            // 查找所有链接
            document.querySelectorAll('a').forEach(a => {
                const href = a.href || '';
                const text = (a.textContent || '').toLowerCase();
                if (href.endsWith('.pdf') || text.includes('pdf') || text.includes('download') ||
                    href.includes('pdfdirect') || href.includes('/pdf/') || href.includes('showPdf')) {
                    links.push({href: a.href, text: a.textContent.trim().substring(0, 50)});
                }
            });
            return links.slice(0, 10);
        }""")

        for link in pdf_found:
            log(f"      找到: {link['text'][:50]} -> {link['href'][:100]}")
            try:
                # 直接下载链接
                async with page.context.expect_page() as new_page_info:
                    await page.evaluate(f"window.open('{link['href']}')")
                # 或者直接用fetch
                resp = await page.request.get(link['href'], timeout=30000)
                body = await resp.body()
                if body[:4] == b'%PDF':
                    with open(filepath, "wb") as f:
                        f.write(body)
                    return True
            except:
                pass

            # 尝试点击链接
            try:
                resp = await page.goto(link['href'], wait_until="commit", timeout=30000)
                body = await resp.body()
                if body[:4] == b'%PDF':
                    with open(filepath, "wb") as f:
                        f.write(body)
                    return True
            except:
                pass

        # 截图查看页面状态（调试用）
        title = await page.title()
        log(f"      页面标题: {title[:80]}")
        body_text = await page.evaluate("document.body.innerText.substring(0, 200)")
        if 'verify' in body_text.lower() or 'captcha' in body_text.lower():
            log(f"      *** 检测到验证页面")

    except Exception as e:
        log(f"      错误: {str(e)[:100]}")

    return False

async def main():
    with open(SCAN_FILE, "r", encoding="utf-8") as f:
        papers = json.load(f)

    downloaded_set = get_downloaded()

    # 筛选有直接URL的OA未下载论文
    targets = []
    for p in papers:
        title_short = p['title'][:70].lower()
        matched = False
        for dt in downloaded_set:
            if title_short in dt or dt in title_short:
                matched = True
                break
        if matched:
            continue
        if p.get('oa_status') == 'closed':
            continue

        url = p.get('best_pdf_url') or ''
        if url and 'ncbi.nlm.nih.gov' not in url:
            targets.append(p)

    log(f"Playwright目标: {len(targets)} 篇\n")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            viewport={"width": 1920, "height": 1080}
        )
        page = await context.new_page()

        success = 0
        for i, paper in enumerate(targets):
            title = paper["title"]
            doi = paper.get("doi", "")
            url = paper.get("best_pdf_url", "")
            status = paper.get("oa_status", "?")
            publisher = paper.get("publisher", "N/A")

            log(f"[{i+1}/{len(targets)}] [{status}] {title[:75]}...")
            log(f"  {publisher[:60]}")

            filename = sanitize_filename(title, doi)
            filepath = OUTPUT_DIR / f"{filename}.pdf"

            if filepath.exists():
                log(f"  [OK] 已存在")
                success += 1
                continue

            ok = await try_page_download(page, url, filepath, context)
            if ok:
                size = os.path.getsize(filepath) // 1024 if filepath.exists() else 0
                log(f"  [OK] {size}KB")
                success += 1
            else:
                log(f"  [FAIL]")

            if (i + 1) % 3 == 0:
                log(f"\n>>> {i+1}/{len(targets)}, 成功: {success}\n")

            await asyncio.sleep(2)

        await browser.close()

    log(f"\n===== Playwright完成: {success}/{len(targets)} =====")

if __name__ == "__main__":
    asyncio.run(main())
