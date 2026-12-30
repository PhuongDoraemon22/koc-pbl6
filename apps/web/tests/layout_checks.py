"""Measure rendered text and controls, including flex links with long captions."""
from pathlib import Path

TABLE_LAYOUT = Path(__file__).with_name('table_layout.js').read_text(encoding='utf-8')
WORKSPACE_THEME_LAYOUT = Path(__file__).with_name('workspace_theme_layout.js').read_text(encoding='utf-8')


def table_layout_findings(page):
    return page.evaluate(TABLE_LAYOUT)


def workspace_theme_findings(page):
    return page.evaluate(WORKSPACE_THEME_LAYOUT)


def assert_table_layout(page):
    findings = table_layout_findings(page)
    assert not findings, f'Content crosses table columns at {page.viewport_size}: {findings}'


def assert_dialog_header(page):
    """Scrolling a data dialog must not paint table rows above its sticky title."""
    dialog = page.locator('.koc-import-dialog[open]')
    if not dialog.count():
        return
    findings = dialog.evaluate('''async dialog => {
        const header=dialog.querySelector(':scope > .dialog-title');
        if(!header)return [];
        const saved=dialog.scrollTop, issues=[];
        for(const fraction of [0,.5,1]) {
            dialog.scrollTop=(dialog.scrollHeight-dialog.clientHeight)*fraction;
            await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
            const d=dialog.getBoundingClientRect(),h=header.getBoundingClientRect();
            const hit=document.elementFromPoint((d.left+d.right)/2,d.top+5);
            if(h.top>d.top+2||!header.contains(hit))issues.push({kind:'sticky-header-gap',fraction,gap:h.top-d.top,hit:hit?.className});
        }
        dialog.scrollTop=saved;
        return issues;
    }''')
    assert not findings, findings
