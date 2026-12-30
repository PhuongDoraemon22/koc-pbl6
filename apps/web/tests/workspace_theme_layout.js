() => {
  if (!document.body.matches(".workspace-page")) return [];
  const issues = [],
    body = getComputedStyle(document.body);
  const context = document.createElement("canvas").getContext("2d");
  const rgb = (value) => {
    context.clearRect(0, 0, 1, 1);
    context.fillStyle = value;
    context.fillRect(0, 0, 1, 1);
    return [...context.getImageData(0, 0, 1, 1).data].slice(0, 3).join(",");
  };
  const token = (name) => rgb(body.getPropertyValue(name).trim());
  const visible = (node) => {
    if (!node.getClientRects().length) return false;
    for (let parent = node; parent; parent = parent.parentElement) {
      if (
        parent.matches("details:not([open])") &&
        !parent.querySelector(":scope > summary")?.contains(node)
      )
        return false;
    }
    return getComputedStyle(node).visibility !== "hidden";
  };
  // Workspaces inherit the original palette rather than replacing it on body.
  const root = getComputedStyle(document.documentElement);
  for (const name of ["--pn", "--ink", "--mu", "--ac", "--ra", "--ln"]) {
    if (token(name) !== rgb(root.getPropertyValue(name).trim()))
      issues.push({ kind: "workspace-palette-override", token: name });
  }
  for (const metric of document.querySelectorAll(".home-metric")) {
    const index = [...metric.classList]
      .find((name) => /^home-tone-\d$/.test(name))
      ?.slice(-1);
    if (
      index !== undefined &&
      rgb(getComputedStyle(metric).backgroundColor) !==
        token(["--a", "--c", "--d", "--f"][index])
    ) {
      issues.push({ kind: "missing-metric-tint", metric: index });
    }
  }
  for (const panel of document.querySelectorAll(
    ".home-progress-fold[open] [aria-labelledby=home-quests-title]",
  )) {
    const style = getComputedStyle(panel);
    if (
      Math.min(parseFloat(style.paddingLeft), parseFloat(style.paddingRight)) <
      18
    )
      issues.push({ kind: "quest-panel-padding" });
    const box = panel.getBoundingClientRect();
    for (const child of panel.querySelectorAll(".home-quest > *, h2")) {
      const rect = child.getBoundingClientRect();
      if (rect.left < box.left + 15 || rect.right > box.right - 15)
        issues.push({
          kind: "quest-content-near-edge",
          text: child.textContent.trim().slice(0, 60),
        });
    }
  }
  for (const summary of document.querySelectorAll(
    ".campaign-transition-menu > summary",
  )) {
    const style = getComputedStyle(summary);
    if (
      Math.min(parseFloat(style.paddingLeft), parseFloat(style.paddingRight)) <
      14
    )
      issues.push({ kind: "stage-control-padding" });
  }
  for (const ring of document.querySelectorAll(
    ".campaign-readiness-ring, .campaign-readiness-ring > b",
  )) {
    if (getComputedStyle(ring).boxShadow === "none")
      issues.push({ kind: "flat-readiness-ring" });
  }
  for (const frame of document.querySelectorAll(
    ".content-calendar-scroll, .campaign-gantt, .calendar-scroll",
  )) {
    if (!visible(frame)) continue;
    const bounds = frame.getBoundingClientRect();
    if (bounds.left < -1 || bounds.right > innerWidth + 1)
      issues.push({ kind: "diagram-frame-overflow" });
  }
  for (const event of document.querySelectorAll(".calendar-event")) {
    if (!visible(event)) continue;
    const cell = event.closest(".content-calendar-day"),
      rect = event.getBoundingClientRect();
    if (cell) {
      const bounds = cell.getBoundingClientRect();
      if (
        rect.left < bounds.left ||
        rect.right > bounds.right + 1 ||
        event.scrollWidth > event.clientWidth + 2
      )
        issues.push({ kind: "calendar-event-overflow" });
    }
  }
  return issues;
};
