() => {
  const root =
    document.querySelector('dialog[open]') ||
    document.querySelector('#studio-content, #workspace-content') ||
    document.body;
  const findings = [];
  const visible = (node) => {
    if (
      !node.getClientRects().length ||
      getComputedStyle(node).visibility === 'hidden'
    )
      return false;
    for (let parent = node; parent; parent = parent.parentElement) {
      if (
        parent.matches('details:not([open])') &&
        !parent.querySelector(':scope > summary')?.contains(node)
      )
        return false;
    }
    return true;
  };
  for (const table of root.querySelectorAll('table')) {
    if (!visible(table)) continue;
    let count = 0;
    for (const cell of table.querySelectorAll('th, td')) {
      if (!visible(cell)) continue;
      const bounds = cell.getBoundingClientRect();
      const style = getComputedStyle(cell);
      const left = bounds.left + parseFloat(style.paddingLeft) - 2;
      const right = bounds.right - parseFloat(style.paddingRight) + 2;
      const walker = document.createTreeWalker(cell, NodeFilter.SHOW_TEXT);
      let text;
      while ((text = walker.nextNode())) {
        if (
          !text.textContent.trim() ||
          !visible(text.parentElement) ||
          text.parentElement.closest('.sr-only, option')
        )
          continue;
        const range = document.createRange();
        range.selectNodeContents(text);
        for (const line of range.getClientRects()) {
          let start = line.left,
            end = line.right;
          // Intentionally clipped ellipses are allowed; visible text spilling is not.
          for (
            let parent = text.parentElement;
            parent && parent !== cell;
            parent = parent.parentElement
          ) {
            if (
              ['hidden', 'clip'].includes(getComputedStyle(parent).overflowX)
            ) {
              const clip = parent.getBoundingClientRect();
              start = Math.max(start, clip.left);
              end = Math.min(end, clip.right);
            }
          }
          if (end > start && (start < left || end > right)) {
            findings.push({
              kind: 'text-outside-cell',
              column: cell.cellIndex + 1,
              text: text.textContent.trim().slice(0, 70),
            });
            count++;
            break;
          }
        }
        if (count >= 10) break;
      }
      for (const control of cell.querySelectorAll('button, a, input, select')) {
        if (!visible(control)) continue;
        const rect = control.getBoundingClientRect();
        if (rect.left < left || rect.right > right) {
          findings.push({
            kind: 'control-outside-cell',
            column: cell.cellIndex + 1,
            text: (
              control.textContent ||
              control.getAttribute('aria-label') ||
              ''
            )
              .trim()
              .slice(0, 70),
          });
          count++;
        }
      }
      if (count >= 10) break;
    }
  }
  return findings;
};
