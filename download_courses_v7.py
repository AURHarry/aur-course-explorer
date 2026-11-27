from pathlib import Path
from urllib.parse import urlsplit, unquote
import tempfile
import json
import time
import argparse
from playwright.sync_api import sync_playwright

URL = 'https://my.aur.edu/ICS/Course_Offerings__Syllabi.jnz?portlet=Summer_Sessions_2017'
OUTPUT = Path.home() / 'aur-courses' / 'downloads'
OUTPUT.mkdir(parents=True, exist_ok=True)

parser = argparse.ArgumentParser(description="Download both public MyAUR summer reports")
parser.add_argument('--output', type=Path, default=OUTPUT)
parser.add_argument("--visible", action="store_true", help="Show browser for debugging")
args = parser.parse_args()
OUTPUT = args.output
OUTPUT.mkdir(parents=True, exist_ok=True)

def wait(page, seconds, found=None):
    until = time.monotonic() + seconds
    while time.monotonic() < until and not (found and found()):
        page.wait_for_timeout(200)

with sync_playwright() as p, tempfile.TemporaryDirectory() as profile:
    default = Path(profile) / 'Default'
    default.mkdir()
    (default / 'Preferences').write_text(json.dumps({'plugins': {'always_open_pdf_externally': True}}))
    context = p.chromium.launch_persistent_context(profile, headless=not args.visible, accept_downloads=True, viewport={"width": 1440, "height": 1000})
    results = {}
    try:
        page = context.pages[0]
        for session in (1, 2):
            urls = []
            label = f'Summer {session} 2027 Course offering by area'
            def detect(item):
                u = urlsplit(item.url)
                if (u.scheme == 'https' and u.hostname == 'my.aur.edu'
                    and '/CRM/Reports/' in u.path and u.path.lower().endswith('.pdf')
                    and label.lower() in unquote(u.path).lower() and item.url not in urls):
                    urls.append(item.url)
                    print(f'Summer {session}: PDF URL detected!', flush=True)
            events = ('request', 'response', 'requestfailed')
            for event in events:
                context.on(event, detect)
            try:
                print(f'Opening MyAUR for Summer {session}...', flush=True)
                if page.is_closed():
                    page = context.new_page()
                page.goto(URL, wait_until='load')
                link = page.get_by_role("link", name=label, exact=True).first
                link.wait_for(state='visible', timeout=30000)
                link.scroll_into_view_if_needed()
                page.bring_to_front()
                wait(page, 2)
                initial_href = link.get_attribute('href') or ''
                print(f"Performing Playwright click: Summer {session}", flush=True)
                link.click(timeout=30000)
                print('Waiting for generated report link...', flush=True)
                deadline = time.monotonic() + 40
                second = None
                while time.monotonic() < deadline and not urls:
                    for candidate_page in context.pages:
                        if candidate_page.is_closed():
                            continue
                        try:
                            anchors = candidate_page.locator('a[href]')
                            for item in anchors.evaluate_all("els => els.map(e => ({href:e.href,text:e.innerText.trim()}))"):
                                u = urlsplit(item['href'])
                                if (u.scheme == 'https' and u.hostname == 'my.aur.edu'
                                    and '/CRM/Reports/' in u.path and u.path.lower().endswith('.pdf')
                                    and label.lower() in unquote(u.path).lower()):
                                    detect(type('Report', (), {'url':item['href']})())
                                    print('Generated PDF hyperlink found in page HTML.', flush=True)
                                    break
                            if urls:
                                break
                            matches = candidate_page.locator('a').filter(has_text=label)
                            for j in range(matches.count()):
                                candidate = matches.nth(j)
                                if candidate.inner_text().strip() != label or not candidate.is_visible():
                                    continue
                                href = candidate.get_attribute('href') or ''
                                if candidate_page != page or href != initial_href or (matches.count() > 1 and j > 0):
                                    second = (candidate_page, candidate)
                                    break
                            if second:
                                break
                        except Exception:
                            continue
                    if second or urls:
                        break
                    live = [x for x in context.pages if not x.is_closed()]
                    if not live:
                        break
                    try:
                        wait(live[0], .5)
                    except Exception:
                        pass
                if second and not urls:
                    print('Second-stage link found; performing Playwright click.', flush=True)
                    second[1].click(timeout=15000)
                if not urls:
                    print('Waiting for PDF network request...', flush=True)
                    deadline = time.monotonic() + 60
                    while not urls and time.monotonic() < deadline:
                        live = [x for x in context.pages if not x.is_closed()]
                        if not live:
                            break
                        try:
                            wait(live[0], .5)
                        except Exception:
                            pass
                if not urls:
                    raise RuntimeError('No matching report URL detected')
                response = context.request.get(urls[0], headers={'Referer':URL},timeout=60000)
                data = response.body()
                if not response.ok or not data.startswith(b'%PDF-'):
                    raise RuntimeError(f'Invalid PDF response (HTTP {response.status})')
                results[session] = data
                print(f'Summer {session}: valid PDF, {len(data)} bytes',flush=True)
            finally:
                for event in events:
                    context.remove_listener(event,detect)
        # Do not publish a partial pair if either download fails.
        for session,data in results.items():
            target = OUTPUT / f'summer{session}.pdf'
            temp = target.with_suffix('.tmp')
            temp.write_bytes(data)
            temp.replace(target)
            print('Saved:',target,flush=True)
        print('SUCCESS: both summer reports downloaded.')
    finally:
        context.close()
