"""Read effective Marketing renderers in the local reference; never touches live data."""

import json

from playwright.sync_api import sync_playwright

from apps.backend.app.core.config import ROOT


def inspect_prototype(page):
    page.route("https://**/*", lambda route: route.abort())
    page.goto(
        next(ROOT.glob("KOC.AI Studio*.html")).as_uri(), wait_until="domcontentloaded"
    )
    return page.evaluate("""() => {
      st.role = 'mk';
      const ids = ['mhome','mkam','mkoc','mshort','mrel','mcl','mnew','mcd','mplan','mstr','msim','mpk','mbq','mhs','mco','mnego','mct','mpay','mbr','mcnt','mcp','mcal','mpost','mres','mperf','mrv','mrep','mmem','acct','nt'];
      const pages = ids.map(id => {
        if (typeof P[id] !== 'function') return {id, exists: false};
        try {
          const doc = new DOMParser().parseFromString(P[id](), 'text/html');
          return {id, exists: true,
            headings: [...doc.querySelectorAll('h1,h2,h3,h4')].map(x => x.textContent.trim()),
            actions: [...new Set([...doc.querySelectorAll('button,a')].map(x => x.textContent.trim()).filter(Boolean))],
            fields: [...doc.querySelectorAll('input,select,textarea')].map(x => ({type: x.type, label: x.getAttribute('aria-label') || x.placeholder || x.name || x.dataset.x})),
            source: P[id].toString()};
        } catch(error) { return {id, exists: true, error: String(error), source: P[id].toString()}; }
      });
      return {navigation: R.mk.nav, hubs: Object.fromEntries(R.mk.nav.filter(([key]) => HUB[key]).map(([key]) => [key, HUB[key]])), reports: REPS.map(x => ({name:x[0], columns:x[1]})), pages};
    }""")


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True)
        result = inspect_prototype(browser.new_page())
        output = ROOT / "test-results" / "marketing-prototype-audit.json"
        output.parent.mkdir(exist_ok=True)
        output.write_text(
            json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        assert all(page["exists"] and "error" not in page for page in result["pages"])
        print(
            json.dumps(
                {
                    "renderers": len(result["pages"]),
                    "reports": len(result["reports"]),
                    "output": str(output),
                }
            )
        )
        browser.close()


if __name__ == "__main__":
    main()
