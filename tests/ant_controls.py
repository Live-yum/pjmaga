"""Actions through actual ARIA comboboxes and the Ant Upload file input."""
from playwright.sync_api import expect

def options(page, box):
    if box.get_attribute("aria-expanded") != "true":
        box.press("ArrowDown")
    expect(box).to_have_attribute("aria-expanded","true")
    
    target=box.get_attribute("aria-controls")
    assert target,"Ant select does not identify its listbox"
    return page.locator(f'[id="{target}"]').locator('xpath=ancestor::div[contains(@class,"ant-select-dropdown")]').locator(".ant-select-item-option")

def pick(page, box, name):
    items=options(page,box)
    items.get_by_text(name,exact=True).click()
    expect(box).to_have_attribute("aria-expanded","false")

def pick_bind(page, tag, label):
    row=page.get_by_test_id("binding-row").filter(has_text="{{"+tag+"}}")
    pick(page,row.get_by_role("combobox"),label)

def put_file(page, content):
    page.locator(".ant-upload input[type=file]").set_input_files(content)

def csp_listener(page):
    page.add_init_script("window.pjCspErrors=[]; document.addEventListener('securitypolicyviolation',e=>window.pjCspErrors.push(e.violatedDirective+':'+e.blockedURI))")

def assert_csp(page):
    assert page.evaluate("window.pjCspErrors") == [],page.evaluate("window.pjCspErrors")
    assert page.locator("style[data-css-hash]").count()>0, "Ant component stylesheet did not register"
