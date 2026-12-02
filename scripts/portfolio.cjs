// Build-time portfolio rendering, reused from the original app.js. No browser APIs.
const DOMAIN_CONFIG = [
  {
    slug: "eda",
    label: "EDA",
    href: "./domains/eda/",
    sizeVariant: "lg",
    subtitle: "Routing / Optimization / Physical Design",
    intro: "Work on physical design, optimization flow, and infrastructure-level debugging across production and research settings.",
    keywords: ["routing", "optimization", "PPA", "physical design", "debugging", "infrastructure"]
  },
  {
    slug: "ic-design",
    label: "IC Design",
    href: "./domains/ic-design/",
    subtitle: "Chip Design / Graduate Research / Implementation",
    intro: "Digital IC architecture and implementation journey from coursework to tapeout-oriented project work.",
    keywords: ["architecture", "implementation", "verification", "chip project", "synthesis", "APR"]
  },
  {
    slug: "systems",
    label: "Systems",
    href: "./domains/systems/",
    subtitle: "Programming / Algorithms / Tooling",
    intro: "Algorithm-heavy software engineering across C++, Python, systems tooling, and practical automation.",
    keywords: ["C++", "Python", "systems", "tools", "algorithms", "backend"]
  },
  {
    slug: "ai",
    label: "AI",
    href: "./domains/ai/",
    sizeVariant: "lg",
    subtitle: "Models / Experiments / Applied Learning",
    intro: "Applied machine learning projects including modeling, experimentation, and interpretation-focused work.",
    keywords: ["deep learning", "modeling", "training", "classification", "inference"]
  },
  {
    slug: "digital-comm",
    label: "Wireless Systems",
    href: "./domains/digital-comm/",
    subtitle: "DSP / Communication Systems / Signal Algorithms",
    intro: "Communication systems and DSP-focused projects spanning algorithm design, implementation, and analysis.",
    keywords: ["DSP", "modulation", "decoding", "beamforming", "signal processing", "communication IC"]
  },
  {
    slug: "explorations",
    label: "Explorations",
    href: "./domains/explorations/",
    subtitle: "Cross-Disciplinary Work / Research Curiosity",
    intro: "Cross-domain projects, self-study directions, and interdisciplinary work outside the core tracks.",
    keywords: ["interdisciplinary", "side projects", "academic breadth", "curiosity", "experiments"]
  }
];

const EXPLORE_LINKS = [
  { group: "Work", label: "GitHub", href: "https://github.com/linkingmon", external: true },
  { group: "Work", label: "LinkedIn", href: "https://linkedin.com/in/linkingmon", external: true },
  { group: "Writing", label: "Blog", href: "/blog/", external: false },
  { group: "Side Quests", label: "Recipe", href: "Recipe/", external: false, siteRelative: true }
];

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[char]);
}

function renderHeader(rootPath) {
  let currentGroup = "";
  const items = EXPLORE_LINKS.map((item) => {
    let group = "";
    if (item.group !== currentGroup) {
      currentGroup = item.group;
      group = `<li class="explore-group-label" role="presentation">${item.group}</li>`;
    }
    const href = item.siteRelative ? `${rootPath}/${item.href}` : item.href;
    return `${group}<li role="none"><a href="${href}" role="menuitem"${item.external ? ' target="_blank" rel="noreferrer noopener"' : ""}>${item.label}</a></li>`;
  }).join("");
  return `<div class="header-inner">
      <a class="brand" href="${rootPath}/">Yu-Cheng Lin</a>
      <nav class="explore-wrap" aria-label="Explore links">
        <button class="explore-trigger" type="button" aria-haspopup="true" aria-expanded="false" aria-controls="explore-menu">Explore</button>
        <ul id="explore-menu" class="explore-menu" role="menu">${items}</ul>
      </nav>
    </div>`;
}

function renderHomeNodes() {
  return DOMAIN_CONFIG.map((domain) => `<a class="domain-node" href="${domain.href}" data-node="${domain.slug}"><span class="domain-label">${domain.label}</span><span class="domain-hint">${domain.subtitle}</span></a>`).join("\n");
}

function normalizeCategory(field) {
  const map = {
    "EDA": ["eda"],
    "IC Design": ["ic-design"],
    "Systems": ["systems"],
    "AI": ["ai"],
    "Digital Comm.": ["digital-comm"],
    "Bio": ["explorations"],
    "BIO": ["explorations"],
    "Other": ["explorations"]
  };
  return map[field] || [];
}

function normalizeLinks(rawLinks) {
  const links = {
    github: [],
    paper: [],
    demo: [],
    linkedin: [],
    leetcode: [],
    email: [],
    external: []
  };

  (rawLinks || []).forEach((link) => {
    const label = String(link.label || "").toLowerCase();
    const url = link.url;
    if (!url) return;

    if (label.includes("github")) links.github.push(url);
    else if (label.includes("paper")) links.paper.push(url);
    else if (label.includes("demo")) links.demo.push(url);
    else if (label.includes("linkedin")) links.linkedin.push(url);
    else if (label.includes("leetcode")) links.leetcode.push(url);
    else if (label.includes("email") || url.startsWith("mailto:")) links.email.push(url);
    else links.external.push(url);
  });

  const hasAny = Object.values(links).some((group) => group.length > 0);
  return hasAny ? links : undefined;
}

function toProject(topic, category, rank) {
  return {
    id: `${category}-${topic.time}-${rank}-${topic.title.replace(/[^a-z0-9]+/gi, "-").toLowerCase()}`,
    title: topic.title,
    category,
    period: topic.time,
    summary: topic.summary || "No summary provided.",
    description: topic.summary || topic.title,
    tags: [topic.type, ...(topic.fields || [])].filter(Boolean),
    featured: false,
    links: normalizeLinks(topic.links)
  };
}

function scoreProject(project) {
  const scoreByType = {
    Work: 30,
    Milestone: 25,
    "Self-Study/Audit": 12,
    "Taken Course": 10
  };

  const type = project.tags.find((tag) => scoreByType[tag]) || "";
  const points = scoreByType[type] || 0;
  const dateScore = Number((project.period || "").replace(/[^0-9]/g, "")) || 0;
  return points * 100000 + dateScore;
}

function projectsByCategory(source) {
  const byCategory = Object.fromEntries(DOMAIN_CONFIG.map((d) => [d.slug, []]));

  (source.topics || []).forEach((topic) => {
    const categories = new Set((topic.fields || []).flatMap(normalizeCategory));
    if (!categories.size && topic.type === "Milestone") {
      categories.add("explorations");
    }
    categories.forEach((category) => {
      byCategory[category].push(toProject(topic, category, byCategory[category].length));
    });
  });

  Object.values(byCategory).forEach((arr) => {
    arr.sort((a, b) => (a.period < b.period ? 1 : -1));
    const top = [...arr].sort((a, b) => scoreProject(b) - scoreProject(a)).slice(0, 3).map((p) => p.id);
    arr.forEach((p) => {
      p.featured = top.includes(p.id);
    });
  });

  return byCategory;
}

function domainBySlug(slug) {
  return DOMAIN_CONFIG.find((d) => d.slug === slug);
}

function linkSet(links) {
  if (!links) return "";

  const renderGroup = (group, baseLabel) => {
    return (group || []).map((url, idx) => {
      const label = idx === 0 ? baseLabel : `${baseLabel} ${idx + 1}`;
      return `<a href="${escapeHtml(url)}" target="_blank" rel="noreferrer noopener">${label}</a>`;
    });
  };

  const items = [
    ...renderGroup(links.linkedin, "LinkedIn"),
    ...renderGroup(links.github, "GitHub"),
    ...renderGroup(links.leetcode, "LeetCode"),
    ...renderGroup(links.email, "Email"),
    ...renderGroup(links.paper, "Paper"),
    ...renderGroup(links.demo, "Demo"),
    ...renderGroup(links.external, "Link")
  ];

  if (!items.length) return "";
  return `<div class="links">${items.join("")}</div>`;
}

function renderTags(tags) {
  const filtered = (tags || []).filter((tag) => tag && tag !== "Taken Course" && tag !== "Work");
  if (!filtered.length) return "";
  return `<div class="tags">${filtered.slice(0, 6).map((t) => `<span>${escapeHtml(t)}</span>`).join("")}</div>`;
}

function groupByField(topics) {
  const grouped = {};
  topics.forEach((item) => {
    (item.fields || []).forEach((field) => {
      if (!grouped[field]) grouped[field] = [];
      grouped[field].push(item);
    });
  });
  return grouped;
}

function renderAboutPage(topics) {

  const grouped = groupByField(topics);
  const bio = (grouped["Bio"] || [])[0];
  const sections = ["Work Experience", "Education", "Awards", "Publications"];

  return `
    <section class="domain-header">
      <p class="eyebrow">About</p>
      <h1>Yu-Cheng Lin</h1>
      <p class="domain-intro">${escapeHtml(bio?.content || "").replace(/\n/g, "<br>")}</p>
      ${bio ? linkSet(normalizeLinks(bio.links)) : ""}
    </section>

    ${sections.map((title) => `
      <section class="archive-section" aria-labelledby="${title.toLowerCase().replace(/[^a-z]+/g, "-")}-heading">
        <h2 class="section-title" id="${title.toLowerCase().replace(/[^a-z]+/g, "-")}-heading">${title}</h2>
        <ul class="archive-list">
          ${(grouped[title] || []).map((entry) => `
            <li>
              <p>${escapeHtml(entry.content)}</p>
              ${linkSet(normalizeLinks(entry.links))}
            </li>
          `).join("") || "<li>No items yet.</li>"}
        </ul>
      </section>
    `).join("")}
  `;
}

function renderDomainPage(slug, byCategory) {
  const domain = domainBySlug(slug);
  if (!domain) throw new Error(`Unknown domain: ${slug}`);

  const projects = byCategory[slug] || [];
  const featured = projects.filter((p) => p.featured);
  const archive = projects.filter((p) => !p.featured);

  return `
    <section class="domain-header">
      <p class="eyebrow">Domain</p>
      <h1>${domain.label}</h1>
      <p class="domain-intro">${domain.intro}</p>
      <div class="keyword-strip">${domain.keywords.map((w) => `<span>${w}</span>`).join("")}</div>
    </section>

    <section aria-labelledby="featured-heading">
      <h2 class="section-title" id="featured-heading">Featured Projects</h2>
      <div class="project-grid">
        ${featured.map((p) => `
          <article class="project-card">
            <h3>${escapeHtml(p.title)}</h3>
            <p class="project-meta">${escapeHtml(p.period || "N/A")}</p>
            <p class="project-summary">${escapeHtml(p.summary)}</p>
            ${renderTags(p.tags)}
            ${linkSet(p.links)}
          </article>
        `).join("") || "<p>No featured items yet.</p>"}
      </div>
    </section>

    <section class="archive-section" aria-labelledby="archive-heading">
      <h2 class="section-title" id="archive-heading">Project Archive</h2>
      <ul class="archive-list">
        ${archive.map((p) => `
          <li>
            <strong>${escapeHtml(p.title)}</strong> <span class="project-meta">(${escapeHtml(p.period || "N/A")})</span>
            <p>${escapeHtml(p.summary)}</p>
            ${renderTags(p.tags)}
            ${linkSet(p.links)}
          </li>
        `).join("") || "<li>No archive items yet.</li>"}
      </ul>
    </section>
  `;
}


module.exports = { DOMAIN_CONFIG, escapeHtml, renderHeader, renderHomeNodes, projectsByCategory, renderAboutPage, renderDomainPage };
