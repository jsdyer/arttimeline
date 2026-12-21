"""Exercise museum exploration offline at the actual project subpath."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json, os, shutil, tempfile, threading
from playwright.sync_api import sync_playwright
ROOT = Path(__file__).resolve().parents[1]
class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args): pass

def main():
    screenshots=ROOT/'browser-checks'; screenshots.mkdir(exist_ok=True)
    fixture=json.loads((ROOT/'web/data/collection.json').read_text())
    expected=len(fixture['records'])+len(json.loads((ROOT/'web/data/mac.json').read_text())['records'])
    with tempfile.TemporaryDirectory() as temp:
        shutil.copytree(ROOT/'dist',Path(temp)/'arttimeline')
        server=ThreadingHTTPServer(('127.0.0.1',0),partial(QuietHandler,directory=temp))
        threading.Thread(target=server.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"));page=browser.new_page(viewport={'width':1280,'height':960})
                errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
                page.route('**/assets/tool-metrics.js',lambda route:route.fulfill(status=200,body=''))
                page.goto(f'http://127.0.0.1:{server.server_port}/arttimeline/')
                page.route("**/api/arttimeline/harvard",lambda r:r.fulfill(headers={"Access-Control-Allow-Origin":"*","Access-Control-Allow-Headers":"Content-Type"},json={"rows":[{"title":"Source match","url":"https://harvardartmuseums.org/record","info":"Source date","year":1900},{"title":"Older work","url":"https://harvardartmuseums.org/older","year":1600},{"title":"Undated","url":"https://harvardartmuseums.org/unknown"}]}))
                page.click("#other-collection summary")
                page.locator("#other-collection [data-example]").first.click()
                page.wait_for_selector("#other-collection li a")
                assert page.inner_text("#other-collection li a")=="Source match"
                page.select_option("#museum-order","date")
                assert page.locator("#other-collection li a").all_text_contents()==["Older work","Source match","Undated"]
                page.select_option("#museum-order","rank")
                assert page.inner_text("#other-collection li a")=="Source match"
                page.fill("#other-query","changed")
                assert page.locator("#other-collection li").count()==0
                page.click("#other-collection summary")
                page.wait_for_function(f"document.querySelectorAll('.art-card').length === {expected}")
                assert f'{expected} works' in page.locator('#result-count').inner_text()
                page.locator('#filter-text').fill('cypresses')
                assert page.locator('.art-card').count()==1
                page.locator('.card-buttons button').first.click()
                assert page.locator('#detail').is_visible()
                assert 'Wheat Field with Cypresses' in page.locator('#detail-body').inner_text()
                page.locator('#close-detail').click()
                page.locator('.card-buttons button').nth(1).click()
                page.locator('#filter-text').fill('')
                page.locator('.card-buttons button').nth(3).click()
                assert page.locator('#compare-grid .compare-item').count()==2
                with page.expect_download() as download:
                    page.locator('#export-json').click()
                assert download.value.suggested_filename=='art-timeline-comparison.json'
                page.locator('#provider').select_option('aic')
                assert page.locator('.art-card').count()==sum(r['provider']=='aic' for r in fixture['records'])
                page.locator('#provider').select_option('nga')
                assert page.locator('.art-card').count()==sum(r['provider']=='nga' for r in fixture['records'])
                page.locator('.card-buttons button').first.click()
                assert 'Print at 300 PPI' in page.locator('#detail-body').inner_text()
                assert page.locator('#detail-body a').filter(has_text='Open full-size image').count()==1
                page.locator('#close-detail').click()
                page.locator('#reset').click()
                # Arbitrary live query route proves no preset-only lookup; unsafe titles render as text.
                page.route('**/public/collection/v1.1/search?*',lambda route:route.fulfill(json={'total':1,'objectIDs':[999999]}))
                page.route('**/public/collection/v1/objects/999999',lambda route:route.fulfill(json={'objectID':999999,'title':'<img src=x onerror=alert(1)>','artistDisplayName':'Fixture artist','objectBeginDate':1801,'objectEndDate':1802,'isPublicDomain':False}))
                page.locator('#search-provider').select_option('met')
                page.locator('#query').fill('an arbitrary new subject')
                page.locator('#search-submit').click()
                page.wait_for_function("document.querySelector('#result-count').textContent === '1 works'")
                assert page.locator('.art-card h3').inner_text()=='<img src=x onerror=alert(1)>'
                assert page.locator('.art-card img').count()==0
                page.locator('#reset').click()
                page.route('**/api/v1/artworks/search?*',lambda route:route.abort())
                page.locator('#search-provider').select_option('aic')
                page.locator('#query').fill('ocean & sky')
                page.locator('#search-submit').click()
                page.wait_for_function("document.querySelector('#status').textContent.includes('Could not reach')")
                assert page.locator('.art-card').count()==expected
                assert page.locator('#status a').get_attribute('href')=='https://www.artic.edu/collection?q=ocean+%26+sky'
                page.locator('#reset').click()
                # A Photo Lab handoff uses only a hex fragment, never a remote museum API search.
                page.evaluate("location.hash = 'colour=487189'")
                page.wait_for_function("document.querySelectorAll('#colour-gallery article').length === 3")
                assert page.input_value('#colour-text') == '#487189'
                assert page.locator('#colour-gallery h3 a').first.get_attribute('href').startswith('https://www.artic.edu/artworks/')
                assert 'Public domain' in page.locator('#colour-gallery .credit').first.inner_text()
                assert page.locator('.art-card').count() == expected
                page.locator('#colour-gallery [data-compare]').first.click()
                assert page.locator('#colour-gallery [data-compare]').first.get_attribute('aria-pressed') == 'true'
                page.fill('#colour-text','AA9900')
                page.click('#colour-form button')
                page.wait_for_function("document.querySelector('#colour-result').textContent.includes('AA9900')")
                assert page.url.endswith('#colour=AA9900')
                page.locator('#colour-presets button').first.click()
                assert page.locator('#colour-share').get_attribute('href') == '#colour=487189'
                page.screenshot(path=str(screenshots/'desktop.png'),full_page=True)
                page.set_viewport_size({'width':390,'height':844})
                assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
                page.screenshot(path=str(screenshots/'mobile.png'),full_page=True)
                page.goto(f'http://127.0.0.1:{server.server_port}/arttimeline/canadian-art/')
                page.locator('main li a').filter(has_text='Sans titre').first.click()
                assert 'Sans titre' in page.inner_text('h1')
                assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
                next_work = page.locator('main nav li a').first
                next_url = next_work.evaluate('(a) => a.href')
                next_work.click()
                assert page.url == next_url
                slug = page.url.rstrip('/').split('/')[-1]
                page.get_by_text('Browse the Montréal selection').click()
                assert page.locator('li:target').get_attribute('id') == slug
                assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
                assert not errors,errors
                browser.close()
        finally: server.shutdown()
    print('Browser checks passed: baseline, filters, details, comparison, export, arbitrary search, safe text and mobile layout')
if __name__=='__main__':main()
