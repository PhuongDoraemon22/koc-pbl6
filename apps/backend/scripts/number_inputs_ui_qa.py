"""Browser acceptance of Vietnamese presentation and canonical form values."""
import json,os
from pathlib import Path
from datetime import UTC,datetime
from playwright.sync_api import sync_playwright,expect

def main():
    report={'checked_at':datetime.now(UTC).isoformat(),'fixture_only':True,'business_records_changed':False,'checks':[],'page_errors':[]}
    with sync_playwright() as pw:
        installed=sorted((Path(os.environ.get('LOCALAPPDATA',''))/'ms-playwright').glob('chromium_headless_shell-*/chrome-headless-shell-win64/chrome-headless-shell.exe'))
        browser=pw.chromium.launch(headless=True,**({'executable_path':str(installed[-1])} if installed else {'channel':'msedge'}))
        page=browser.new_page(viewport={'width':1100,'height':1000})
        page.on('pageerror',lambda error:report['page_errors'].append(str(error)))
        page.goto('http://127.0.0.1:8000/auth/login')
        page.evaluate('''async()=>{
          const numeric=await import('/static/js/number-inputs.js');window.numericQA=numeric;
          document.body.insertAdjacentHTML('beforeend',`<section style="width:min(680px,90vw);margin:24px auto;padding:20px" class="card"><h2>Kiểm tra ô nhập số</h2><form id="numeric-qa">
            <label>Số tiền đồng<input class="inp" id="qa-amount" name="amount_vnd" type="number" min="0" max="100000000" step="0.01" value="1000" required></label>
            <label>Ngân sách triệu<input class="inp" id="qa-budget" name="budget_million" type="number" min="0" max="1000" step="0.01" value="1.5"></label>
            <label>Lượt xem<input class="inp" id="qa-views" name="target_views" type="number" min="0" max="2147483647" step="1" value="10000"></label>
            <label>Mục tiêu tương tác<input class="inp" id="qa-engagements" name="target_engagements" type="number" min="0" max="2147483647" step="1" value="5000"></label>
            <label>Doanh thu mục tiêu (triệu)<input class="inp" id="qa-revenue" name="target_revenue_million" type="number" min="0" max="100000000" step="0.01" value="10"></label>
            <label>Điện thoại định danh<input id="qa-phone" name="phone" type="number" value="12345"></label>
            <label>Chỉ đọc<input id="qa-readonly" name="fee_million" type="number" value="5" readonly></label>
          </form></section>`);numeric.initializeNumericInputs();
        }''')
        amount=page.locator('#qa-amount');expect(amount).to_have_attribute('data-number-input','')
        expect(amount).to_have_value('1.000')
        amount.fill('1234567.89');expect(amount).to_have_value('1.234.567,89')
        assert page.evaluate("new FormData(document.querySelector('#numeric-qa')).get('amount_vnd')")=='1234567.89'
        amount.fill('0');expect(amount).to_have_value('0');assert page.evaluate("document.querySelector('#qa-amount').checkValidity()")
        amount.fill('100.000.001');assert not page.evaluate("document.querySelector('#qa-amount').checkValidity()")
        amount.fill('1,2,3');assert not page.evaluate("document.querySelector('#qa-amount').checkValidity()")
        amount.fill('5,25');assert page.evaluate("new FormData(document.querySelector('#numeric-qa')).get('amount_vnd')")=='5.25'
        budget=page.locator('#qa-budget');expect(budget).to_have_value('1,5')
        budget.locator('xpath=..').get_by_role('button',name='10 triệu',exact=True).click()
        expect(budget).to_have_value('10')
        assert page.evaluate("new FormData(document.querySelector('#numeric-qa')).get('budget_million')")=='10'
        expect(budget.locator('xpath=..')).to_contain_text('10.000.000 đồng')
        page.evaluate("document.querySelector('#qa-budget').value='123.500'")
        assert page.evaluate("new FormData(document.querySelector('#numeric-qa')).get('budget_million')")=='123.5'
        expect(budget).to_have_value('123,5')
        expect(page.locator('#qa-phone')).to_have_attribute('type','number')
        assert page.locator('#qa-readonly').locator('xpath=..').locator('button:not([disabled])').count()==0
        page.locator('#qa-views').fill('12345');expect(page.locator('#qa-views')).to_have_value('12.345')
        assert page.evaluate("new FormData(document.querySelector('#numeric-qa')).get('target_views')")=='12345'
        views=page.locator('#qa-views');views.locator('xpath=..').get_by_role('button',name='100.000',exact=True).click()
        expect(views).to_have_value('100.000');assert page.evaluate("new FormData(document.querySelector('#numeric-qa')).get('target_views')")=='100000'
        engagements=page.locator('#qa-engagements');engagements.locator('xpath=..').get_by_role('button',name='10.000',exact=True).click()
        expect(engagements).to_have_value('10.000');assert page.evaluate("new FormData(document.querySelector('#numeric-qa')).get('target_engagements')")=='10000'
        revenue=page.locator('#qa-revenue');revenue.locator('xpath=..').get_by_role('button',name='20 triệu',exact=True).click()
        expect(revenue).to_have_value('20');assert page.evaluate("new FormData(document.querySelector('#numeric-qa')).get('target_revenue_million')")=='20'
        page.evaluate("document.querySelector('#qa-amount').setCustomValidity('Điều kiện nghiệp vụ cần kiểm tra')")
        page.evaluate("new FormData(document.querySelector('#numeric-qa'))")
        assert page.evaluate("document.querySelector('#qa-amount').validationMessage")=='Điều kiện nghiệp vụ cần kiểm tra'
        page.evaluate("document.querySelector('#qa-amount').setCustomValidity('')")
        page.evaluate("document.querySelector('#numeric-qa').reset()")
        expect(amount).to_have_value('1.000');expect(budget).to_have_value('1,5')
        report['checks']=['Vietnamese separators','decimal and zero','min/max/invalid input','canonical FormData units','quick amount presets','view/engagement/revenue target presets','programmatic values','identifier exclusion','readonly presets','integer counts','form reset']
        folder=Path('test-results/numeric-inputs');folder.mkdir(parents=True,exist_ok=True)
        for width in (1100,390):
            page.set_viewport_size({'width':width,'height':1000})
            assert not page.evaluate('document.documentElement.scrollWidth>innerWidth+1')
            page.locator('#numeric-qa').screenshot(path=str(folder/f'fields-{width}.png'))
        browser.close()
    assert not report['page_errors'],report['page_errors']
    Path('data/reports/number-inputs-live-qa.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
