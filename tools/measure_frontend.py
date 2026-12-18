"""Measure the built local frontend in fresh Chromium contexts, not a public deployment."""
import json,os,statistics,sys,tempfile,threading,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from playwright.sync_api import sync_playwright,expect
from pm.server import FRONTEND,Server,Store

def main():
    with tempfile.TemporaryDirectory() as tmp:
        server=Server(("127.0.0.1",0),Store(tmp))
        t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
        origin=f"http://127.0.0.1:{server.server_port}"
        cold=[]
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch(executable_path=os.environ.get("PJ_CHROMIUM") or None)
                for _ in range(3):
                    ctx=browser.new_context()
                    page=ctx.new_page();start=time.perf_counter();page.goto(origin)
                    expect(page.get_by_role("button",name="新建第一个项目")).to_be_visible()
                    elapsed=(time.perf_counter()-start)*1000
                    resources=page.evaluate("performance.getEntriesByType('resource').filter(x=>new URL(x.name).pathname.startsWith('/assets/')).map(x=>({path:new URL(x.name).pathname,gzip:x.encodedBodySize,raw:x.decodedBodySize}))")
                    assert resources and not any("/table-" in r["path"] for r in resources)
                    assert 0<sum(r["gzip"] for r in resources)<155_000,resources
                    cold.append({"ms":round(elapsed,1),"requests":len(resources),"gzip":sum(r["gzip"] for r in resources),"raw":sum(r["raw"] for r in resources)})
                    ctx.close()
                browser.close()
        finally:
            server.shutdown();server.server_close();t.join()
    assets=FRONTEND/"assets"
    raw=sum(x.stat().st_size for x in assets.iterdir() if x.suffix in (".js",".css"))
    gz=sum(x.stat().st_size for x in assets.glob("*.gz"))
    assert 0<gz<340_000 and 0<raw<1_050_000,(raw,gz)
    print(json.dumps({"cold_first_screen":cold,"median_ready_ms":statistics.median(x["ms"] for x in cold),"all_bundle_js_css_raw":raw,"all_bundle_js_css_gzip":gz},ensure_ascii=False))
if __name__=="__main__":main()
