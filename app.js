document.documentElement.classList.add("has-js");

function initHeader() {
  const host = document.querySelector(".site-header");
  if (!host) return;
  const wrap = host.querySelector(".explore-wrap");
  const trigger = host.querySelector(".explore-trigger");
  const menu = host.querySelector("#explore-menu");
  let closeTimer = null;

  const clearCloseTimer = () => {
    if (closeTimer) {
      clearTimeout(closeTimer);
      closeTimer = null;
    }
  };

  const scheduleClose = () => {
    clearCloseTimer();
    closeTimer = setTimeout(() => setOpen(false), 140);
  };

  const setOpen = (isOpen) => {
    trigger.setAttribute("aria-expanded", String(isOpen));
    menu.dataset.open = String(isOpen);
  };

  trigger.addEventListener("click", () => {
    setOpen(trigger.getAttribute("aria-expanded") !== "true");
  });

  wrap.addEventListener("mouseenter", () => {
    clearCloseTimer();
    setOpen(true);
  });
  wrap.addEventListener("mouseleave", scheduleClose);
  wrap.addEventListener("focusin", () => {
    clearCloseTimer();
    setOpen(true);
  });
  wrap.addEventListener("focusout", (event) => {
    if (!wrap.contains(event.relatedTarget)) scheduleClose();
  });

  document.addEventListener("click", (event) => {
    if (!wrap.contains(event.target)) {
      clearCloseTimer();
      setOpen(false);
    }
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      clearCloseTimer();
      setOpen(false);
    }
  });
}

function layoutHomeNodes() {
  const grid = document.getElementById("domains-grid");
  if (!grid) return;

  const nodes = Array.from(grid.querySelectorAll(".domain-node"));
  if (!nodes.length) return;

  const isPhone = window.matchMedia("(max-width: 560px)").matches;
  const rect = grid.getBoundingClientRect();
  const width = rect.width;
  const viewportHeight = window.innerHeight || document.documentElement.clientHeight;

  if (isPhone) {
    const size = Math.round(Math.max(112, Math.min(168, width * 0.32)));
    const height = Math.round(
      Math.max(size * 2.45, Math.min(viewportHeight * 0.72, size * 3.2))
    );
    grid.style.height = `${height}px`;


    const anchors = [
      [0.12, 0.08],
      [0.57, 0.04],
      [0.3, 0.29],
      [0.03, 0.54],
      [0.52, 0.5],
      [0.26, 0.75]
    ];

    nodes.forEach((node, idx) => {
      const [ax, ay] = anchors[idx] || [0.25, 0.25];
      const jitterX = (((idx * 37 + Math.round(width)) % 17) - 8) * 0.006;
      const jitterY = (((idx * 29 + Math.round(width)) % 13) - 6) * 0.008;
      const maxLeft = Math.max(0, width - size);
      const maxTop = Math.max(0, height - size);
      const left = Math.round(Math.min(maxLeft, Math.max(0, (ax + jitterX) * width)));
      const top = Math.round(Math.min(maxTop, Math.max(0, (ay + jitterY) * height)));

      node.style.width = `${size}px`;
      node.style.left = `${left}px`;
      node.style.top = `${top}px`;
      node.style.setProperty("--node-size", `${size}px`);
      node.style.animationName = "";
      node.style.animationDuration = "";
      node.style.animationDelay = "";
      node.style.zIndex = String(10 + idx);
    });
    return;
  }


  grid.style.height = "";
  nodes.forEach((node) => {
    node.style.left = "";
    node.style.top = "";
    node.style.width = "";
    node.style.removeProperty("--node-size");
    node.style.animationName = "";
    node.style.animationDuration = "";
    node.style.animationDelay = "";
    node.style.zIndex = "";
  });
}

let layoutRaf = 0;
function scheduleHomeLayout() {
  if (layoutRaf) cancelAnimationFrame(layoutRaf);
  layoutRaf = requestAnimationFrame(() => {
    layoutHomeNodes();
    layoutRaf = 0;
  });
}

function initHomeNodes() {
  document.querySelectorAll(".domain-node").forEach((node) => {
    node.addEventListener("click", (event) => {
      if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      node.classList.add("is-entering");
      setTimeout(() => { window.location.href = node.href; }, 180);
    });
  });
  scheduleHomeLayout();
}

initHeader();
initHomeNodes();
window.addEventListener("resize", scheduleHomeLayout);
