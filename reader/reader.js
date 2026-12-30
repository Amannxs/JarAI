const $ = (id) => document.getElementById(id);
const node = (tag, text) => {
  const el = document.createElement(tag);
  el.textContent = text;
  return el;
};
const languages = {
  en: "English",
  hi: "हिन्दी",
  mr: "मराठी",
  hinglish: "Hinglish",
};
const local = location.pathname.startsWith("/reader/");
if (local) $("admin").href = "/admin";
const issue = document.documentElement.dataset.issue;
const api = "/api/v1/editions";
let lang = "en",
  page = 1,
  category = "",
  edition,
  version = 0;
function button(parent, title, active, fn) {
  const b = node("button", title);
  b.className = active ? "on" : "";
  b.setAttribute("aria-pressed", String(active));
  b.onclick = fn;
  $(parent).append(b);
}
function reset() {
  page = 1;
  category = "";
  $("query").value = "";
}
async function get(url) {
  const r = await fetch(url);
  if (r.status === 401) location.replace("/api/v1/admin");
  if (!r.ok) throw Error();
  return r.json();
}
async function load() {
  const current = ++version;
  $("print").disabled = true;
  try {
    const result = local
      ? await get(api + "/" + $("archive").value + "/" + lang)
      : issue ? await get("./" + $("archive").value + "/" + lang + ".json") : sample(lang);
    if (current !== version) return;
    edition = result;
    $("print").disabled = false;
    document.documentElement.lang = lang === "hinglish" ? "hi-Latn" : lang;
    $("date").textContent = local || issue
      ? result.dates.join(" · ")
      : "Harbour City • Special issue";
    $("label").textContent = local
      ? "Private draft"
      : issue ? "AI-generated student edition" : "Demo · Fictional stories";
    $("print").textContent = result.pdf_url ? "Download PDF" : "Print page";
    draw();
  } catch {
    if (version === current) {
      edition = null;
      $("stories").replaceChildren();
      $("section").textContent = "Edition unavailable. Refresh to retry.";
    }
  }
}
function draw() {
  if (!edition) return;
  for (const id of ["languages", "categories", "pager", "stories"])
    $(id).replaceChildren();
  for (const [l, name] of Object.entries(languages))
    button("languages", name, lang === l, async () => {
      const focus = [...document.querySelectorAll("article")].find(
        (a) => a.getBoundingClientRect().bottom > 0,
      );
      const top = focus?.getBoundingClientRect().top;
      lang = l;
      await load();
      if (focus && scrollY > 0 && $(focus.id))
        scrollBy(0, $(focus.id).getBoundingClientRect().top - top);
    });
  const all = edition.pages.flatMap((p) => p.stories);
  for (const c of ["", ...new Set(all.map((s) => s.category))])
    button("categories", c || "All news", category === c, () => {
      category = c;
      draw();
    });
  const q = $("query").value.trim().toLowerCase();
  const filtered = category || q;
  const items = filtered
    ? all.filter(
        (s) =>
          (!category || s.category === category) &&
          [s.headline, s.publisher, ...s.paragraphs]
            .join(" ")
            .toLowerCase()
            .includes(q),
      )
    : edition.pages[page - 1].stories;
  $("section").textContent = filtered
    ? items.length + " results"
    : page === 1
      ? "Front page"
      : "Page " + page;
  for (const p of edition.pages)
    button("pager", p.number, !filtered && page === p.number, () => {
      reset();
      page = p.number;
      draw();
    });
  if (!items.length)
    $("stories").append(node("p", "No matching stories. Try another search."));
  for (const s of items) {
    const a = node("article", "");
    a.id = "story-" + s.id;
    a.append(node("small", s.category), node("h3", s.headline));
    if (s.image_url) {
      const img = new Image();
      img.src = s.image_url;
      img.alt = s.headline;
      img.onerror = () => img.remove();
      a.append(img);
    }
    const info = node("div", s.publisher + "  ·  " + s.date);
    if (/^https?:\/\//.test(s.source)) {
      const link = node("a", "Source ↗");
      link.href = s.source;
      link.target = "_blank";
      link.rel = "noreferrer";
      info.append("  ·  ", link);
    }
    const copy = node("section", "");
    copy.className = "copy";
    for (const p of s.paragraphs) copy.append(node("p", p));
    a.append(info, copy);
    $("stories").append(a);
  }
}
$("query").oninput = draw;
$("archive").onchange = () => {
  reset();
  if (issue) {
    const url = new URL(location.href);
    url.searchParams.set("date", $("archive").value);
    history.replaceState(null, "", url);
  }
  load();
};
$("size").onclick = () => document.body.classList.toggle("large");
$("print").onclick = () => {
  if (!edition?.pdf_url) return window.print();
  const link = node("a", "");
  link.href = edition.pdf_url;
  link.download = "JarAI-" + edition.dates.join("-") + "-" + edition.language + ".pdf";
  link.click();
};
async function publicIssues() {
  let dates = [];
  try {
    const archive = await get("./archive.json");
    dates = archive.filter((date) => /^\d{4}-\d{2}-\d{2}$/.test(date));
  } catch {
    // Older exports contain only the embedded issue date.
  }
  return [...new Set([...dates, issue])].sort().reverse()
    .map((id) => ({ id, dates: [id] }));
}
async function init() {
  const runs = local
    ? await get(api)
    : issue ? await publicIssues() : [{ id: "sample", dates: ["Demo edition"] }];
  if (!runs.length) {
    $("section").textContent = "No completed editions available";
    return;
  }
  for (const r of runs)
    $("archive").add(
      new Option(
        r.dates.join(" · ") + (local ? " / " + r.id.slice(-6) : ""),
        r.id,
      ),
    );
  if (issue) {
    const requested = new URLSearchParams(location.search).get("date");
    if (runs.some((run) => run.id === requested)) $("archive").value = requested;
  }
  await load();
}
init().catch(() => {
  $("section").textContent = "Could not load archive";
});
