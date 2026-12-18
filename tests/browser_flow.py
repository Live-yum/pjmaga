"""Run from repository root: python -m tests.browser_flow (or PYTHONPATH=. python tests/browser_flow.py)."""
import io,os,sys,tempfile,threading
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from playwright.sync_api import sync_playwright,expect
from docx import Document
from openpyxl import load_workbook
from pm.server import Server,Store
from test_project import fixtures
from ant_controls import options,pick,pick_bind,put_file,assert_csp,csp_listener
def main():
    with tempfile.TemporaryDirectory() as tmp:
        srv=Server(("127.0.0.1",0),Store(tmp));t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
        try:
            with sync_playwright() as tool:
                browser=tool.chromium.launch(executable_path=os.environ.get("PJ_CHROMIUM") or None)
                page=browser.new_page(accept_downloads=True);origin="http://127.0.0.1:"+str(srv.server_port);outside=[];errors=[]
                def restrict(route):
                    if route.request.url.startswith(origin+"/"):route.continue_()
                    else:outside.append(route.request.url);route.abort()
                page.set_default_timeout(7500);csp_listener(page);page.route("**/*",restrict);page.on("pageerror",lambda e:errors.append(str(e)));page.goto(origin)
                page.get_by_role("button",name="新建第一个项目").click()
                page.get_by_label("项目名称").fill("离线核验");page.get_by_label("甲方",exact=True).fill("示例甲方")
                page.get_by_label("金额",exact=True).fill("100.05");page.get_by_role("button",name="＋ 添加明细").click()
                page.get_by_label("明细名称",exact=True).fill("设备一");page.get_by_role("button",name="保存项目").click()
                expect(page.get_by_role("heading",name="离线核验")).to_be_visible()
                doc,book,png=fixtures()
                page.get_by_role("button",name="签名图片",exact=True).click()
                put_file(page,{"name":"demo.png","mimeType":"image/png","buffer":png})
                page.get_by_role("button",name="上传并保存").click();expect(page.get_by_test_id("file-row").filter(has_text="demo.png")).to_be_visible()
                for ext,raw in (("docx",doc),("xlsx",book)):
                    page.get_by_role("button",name="模板与出件",exact=True).click()
                    put_file(page,{"name":"合同."+ext,"mimeType":"application/octet-stream","buffer":raw})
                    page.get_by_role("button",name="上传并保存").click()
                    row=page.get_by_test_id("file-row").filter(has_text="合同."+ext);row.get_by_role("button",name="绑定与生成").click()
                    for tag,label in (("项目","项目名称"),("签名","签名图片（可选）"),("签字日","留给手写（下划线）")):
                        pick_bind(page,tag,label)
                    if ext=="xlsx":pick_bind(page,"金额","金额")
                    page.get_by_role("button",name="保存绑定",exact=True).click();expect(page.locator(".feedback")).to_have_text("字段绑定已保存")
                    if ext=="docx":
                        pick(page,page.get_by_role("combobox",name="本次签名",exact=True),"demo.png")
                        page.get_by_label("我有权在这份文件中使用所选签名").check()
                    page.get_by_role("button",name="生成并归档",exact=True).click()
                    expect(page.get_by_text("已归档",exact=True)).to_be_visible()
                    with page.expect_download() as d:page.get_by_role("link",name="下载",exact=True).click()
                    path=d.value.path()
                    if ext=="docx":
                        file=Document(path);assert file.paragraphs[0].text=="合同：离线核验" and len(file.inline_shapes)==1
                    else:
                        with open(path,"rb") as fh:bk=load_workbook(io.BytesIO(fh.read()))
                        assert bk.active["B2"].value==100.05 and bk.active["A4"].data_type=="f" and bk.active["A3"].value=="____________";bk.close()
                    page.get_by_role("button",name="返回模板列表").click()
                page.get_by_role("button",name="生成记录",exact=True).click();expect(page.get_by_test_id("file-row")).to_have_count(2)
                page.get_by_test_id("file-row").filter(has_text=".docx").get_by_role("button",name="快照详情").click()
                expect(page.get_by_role("heading",name="文件快照")).to_be_visible()
                expect(page.locator(".snapshot .ant-descriptions")).to_have_count(2)
                page.reload();page.get_by_role("button",name="离线核验",exact=True).click()
                expect(page.get_by_label("甲方",exact=True)).to_have_value("示例甲方")
                page.get_by_role("button",name="＋ 新建").click();page.get_by_label("项目名称").fill("第二个项目");page.get_by_role("button",name="保存项目").click()
                expect(page.get_by_role("heading",name="第二个项目")).to_be_visible();page.get_by_role("button",name="模板与出件",exact=True).click()
                with page.expect_download() as demo:page.get_by_role("link",name="示例 Word 交付确认单").click()
                assert Document(demo.value.path()).tables
                page.get_by_role("button",name="从其他项目选择").click()
                pick(page,page.get_by_role("combobox",name="选择可复用模板",exact=True),"离线核验 · 合同.docx")
                page.get_by_role("button",name="复制到本项目").click()
                page.get_by_role("button",name="绑定与生成").click()
                expect(page.get_by_test_id("binding-row").filter(has_text="{{项目}}").locator(".ant-select-selection-item")).to_have_text("项目名称")
                sig=page.get_by_role("combobox",name="本次签名",exact=True)
                expect(options(page,sig)).to_have_count(1);sig.press("Escape")
                page.get_by_role("button",name="生成并归档").click()
                with page.expect_download() as d:page.get_by_role("link",name="下载",exact=True).click()
                result=Document(d.value.path());assert result.paragraphs[0].text=="合同：第二个项目" and len(result.inline_shapes)==0
                expect(page.locator("form.ant-form")).to_have_count(2)
                assert_csp(page)
                assert not outside and not errors,(outside,errors)
                print("PASS Chromium: project → two templates → bind → authorized/blank signatures → native downloads → archive/reload; external requests: 0")
                browser.close()
        finally:srv.shutdown();srv.server_close();t.join()
if __name__=="__main__":main()
