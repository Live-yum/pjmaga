"""Real Chromium gestures for responsive reflow, keyboard focus and cancel/delete."""
import io
import os
import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from playwright.sync_api import expect, sync_playwright
from pm.server import Server, Store
from test_project import fixtures
from ant_controls import pick,pick_bind,put_file,assert_csp,csp_listener


def check_layout(page, name, widths=(320, 390, 768, 1366)):
    for width in widths:
        page.set_viewport_size({"width": width, "height": 850})
        page.evaluate("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
        sizes = page.evaluate("""
        () => ({
            content: document.documentElement.scrollWidth,
            available: document.documentElement.clientWidth,
            controls: [...document.querySelectorAll('button, a.ant-btn, .ant-input, .ant-input-affix-wrapper, .ant-select-selector')]
                .filter(e => e.getClientRects().length && !e.closest('.ant-select-selection-search, .ant-upload, .ant-modal-root, .ant-select-dropdown') && !(e.matches('.ant-input') && e.parentElement.closest('.ant-input-affix-wrapper')))
                .map(e => [e.getBoundingClientRect().width, e.getBoundingClientRect().height, e.textContent.trim()])
        })
        """)
        assert sizes["content"] <= sizes["available"], (name,width,sizes)
        assert all(w >= 43.5 and h >= 43.5 for w,h,_ in sizes["controls"]), (name,width,sizes["controls"])


def run(browser, server):
    page = browser.new_page(locale="zh-CN", viewport={"width": 320, "height": 850}, has_touch=True, is_mobile=True, accept_downloads=True)
    page.set_default_timeout(7000)
    origin = "http://127.0.0.1:" + str(server.server_port)
    external, errors = [], []
    def gate(route):
        if route.request.url.startswith(origin+"/"):
            route.continue_()
        else:
            external.append(route.request.url)
            route.abort()
    page.route("**/*", gate)
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    def btn(title):
        return page.get_by_role("button", name=title, exact=True)
    def heading(title):
        return page.get_by_role("heading", name=title, exact=True)
    def separate(name, control):
        put_file(page,control)
        btn("上传并保存").tap()
        expect(page.get_by_test_id("file-row").filter(has_text=name)).to_be_visible()
    def width320():
        page.set_viewport_size({"width": 320, "height": 850})

    csp_listener(page);page.goto(origin)
    page.keyboard.press("Tab")
    expect(page.get_by_role("link", name="跳到主要内容")).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.locator("#main")).to_be_focused()
    check_layout(page,"welcome");width320()
    btn("新建第一个项目").focus()
    page.keyboard.press("Enter")
    expect(heading("新建项目")).to_be_focused()
    btn("保存项目").tap()
    name = page.get_by_label("项目名称 *",exact=True)
    expect(name).to_have_attribute("aria-invalid","true")
    expect(name).to_be_focused()
    expect(page.locator(".ant-form-item-explain-error").filter(has_text="请填写项目名称")).to_be_visible()
    title = "示例园区材料归档与验收｜" + "DEMO" * 18
    name.fill(title)
    name.press("Tab")
    expect(name).not_to_have_attribute("aria-invalid","true")
    page.get_by_label("甲方",exact=True).fill("离线演示甲方")
    btn("＋ 添加明细").tap()
    expect(page.get_by_label("明细名称",exact=True)).to_be_focused()
    page.get_by_label("明细名称",exact=True).fill("示例设备")
    check_layout(page,"create");width320()
    btn("保存项目").tap()
    expect(heading(title)).to_be_focused()
    check_layout(page,"project");width320()
    toggle = btn("项目列表")
    expect(toggle).to_have_attribute("aria-expanded","false")
    toggle.tap()
    expect(toggle).to_have_attribute("aria-expanded","true")
    expect(page.get_by_label("查找项目",exact=True)).to_be_focused()
    expect(page.get_by_role("navigation",name="项目",exact=True).get_by_role("button",name=title)).to_have_attribute("aria-current","page")
    page.get_by_label("查找项目",exact=True).fill("没有匹配")
    expect(page.get_by_text("没有匹配的项目。")).to_be_visible()
    page.get_by_label("查找项目",exact=True).clear()
    expect(page.get_by_role("navigation",name="项目",exact=True).get_by_role("button",name=title)).to_be_visible()
    toggle.tap()

    edit = page.get_by_label("甲方",exact=True)
    edit.fill("不要保存")
    trigger = btn("材料归档")
    trigger.focus();page.keyboard.press("Enter")
    modal = page.get_by_role("dialog",name="放弃未保存的修改？")
    expect(modal).to_be_visible()
    expect(modal.get_by_role("button",name="取消")).to_be_focused()
    page.keyboard.press("Tab")
    expect(modal.get_by_role("button",name="放弃修改")).to_be_focused()
    page.keyboard.press("Escape")
    expect(modal).not_to_be_visible();expect(trigger).to_be_focused();expect(edit).to_have_value("不要保存")
    page.keyboard.press("Enter")
    modal.get_by_role("button",name="放弃修改").tap()
    expect(heading("上传项目材料")).to_be_visible()
    expect(btn("材料归档")).to_have_attribute("aria-current","page")
    content = "虚构项目材料".encode()
    filename = "设备附件-" + "DEMO" * 16 + ".txt"
    page.get_by_label("材料分类").fill("交付测试")
    separate(filename,{"name": filename,"mimeType":"text/plain","buffer":content})
    check_layout(page,"material");width320()
    with page.expect_download() as req:
        page.get_by_role("link",name="下载",exact=True).tap()
    assert req.value.path().read_bytes() == content
    btn("删除").tap()
    delete = page.get_by_role("dialog",name="删除本地文件？")
    expect(delete).to_be_visible()
    expect(delete.get_by_role("button",name="取消")).to_be_focused()
    delete.get_by_role("button",name="取消").tap()
    expect(page.get_by_text(filename,exact=True)).to_be_visible()
    btn("删除").tap()
    delete.get_by_role("button",name="删除文件").tap()
    expect(page.get_by_text(filename,exact=True)).not_to_be_visible()

    btn("签名图片").tap();expect(heading("上传签名图片")).to_be_visible()
    doc, book, png = fixtures()
    separate("演示签名.png",{"name":"演示签名.png","mimeType":"image/png","buffer":png})
    check_layout(page,"signature");width320()
    btn("模板与出件").tap();expect(heading("上传母版")).to_be_visible()
    btn("从其他项目选择").tap()
    expect(btn("从其他项目选择")).to_have_attribute("aria-expanded","true")
    expect(page.get_by_text("没有匹配的其他项目模板。")).to_be_visible()
    btn("从其他项目选择").tap()
    expect(btn("从其他项目选择")).to_have_attribute("aria-expanded","false")
    separate("报价表.xlsx",{"name":"报价表.xlsx","mimeType":"application/octet-stream","buffer":book})
    check_layout(page,"templates");width320()
    btn("绑定与生成").tap();expect(heading("字段绑定")).to_be_visible()
    for k,v in [("项目","项目名称"),("金额","金额"),("签名","签名图片（可选）"),("签字日","留给手写（下划线）")]:
        pick_bind(page,k,v)
    page.get_by_label("目标单元格").fill("H18")
    btn("绑定单元格").tap()
    target = page.get_by_role("combobox",name="报价!H18 对应字段",exact=True)
    expect(target).to_be_focused()
    pick(page,target,"甲方")
    consent = page.get_by_label("我有权在这份文件中使用所选签名")
    expect(consent).to_be_disabled()
    pick(page,page.get_by_role("combobox",name="本次签名",exact=True),"演示签名.png")
    expect(consent).to_be_enabled()
    btn("生成并归档").tap()
    expect(consent).to_be_focused()
    expect(page.locator(".feedback").filter(has_text="请先确认本次签名授权")).to_be_visible()
    consent.check()
    check_layout(page,"binding");width320()
    btn("生成并归档").tap()
    expect(page.get_by_text("已归档",exact=True)).to_be_visible()
    with page.expect_download() as req:
        page.get_by_role("link",name="下载",exact=True).tap()
    from openpyxl import load_workbook
    book = load_workbook(io.BytesIO(req.value.path().read_bytes()))
    assert book.active["H18"].value == "离线演示甲方" and len(book.active._images) == 1
    book.close()
    btn("返回模板列表").tap()
    btn("生成记录").tap()
    btn("快照详情").tap()
    expect(btn("快照详情")).to_have_attribute("aria-expanded","true")
    expect(page.get_by_text("已插入",exact=True)).to_be_visible()
    expect(page.get_by_text("虚构项目材料",exact=True)).not_to_be_visible()
    check_layout(page,"snapshot");width320()
    btn("快照详情").tap();expect(btn("快照详情")).to_have_attribute("aria-expanded","false")
    expect(heading("文件快照")).not_to_be_visible()
    btn("基础信息").tap();expect(edit).to_have_value("离线演示甲方")
    assert_csp(page)
    assert not external and not errors,(external,errors)
    page.close()


def main():
    with tempfile.TemporaryDirectory() as tmp:
        server = Server(("127.0.0.1",0),Store(tmp))
        t = threading.Thread(target=server.serve_forever,daemon=True);t.start()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=os.environ.get("PJ_CHROMIUM") or None)
                run(browser,server);browser.close()
        finally:
            server.shutdown();server.server_close();t.join()
    print("PASS 320/390/768/1366 px: no horizontal overflow; touch targets; keyboard/error/dialog focus; native downloads; no external requests")


if __name__ == "__main__":
    main()
