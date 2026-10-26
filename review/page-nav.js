"use strict";
/**
 * A video's page is long (video, review, script, publish kit, upload, On YouTube). A bar that stays
 * under the top bar jumps to each section and shows which one you are reading; a "Top" button
 * appears once you have scrolled down. Sections that are hidden right now get no chip.
 */
const PAGE_SECTIONS = [
  ["Video", "#creator-player-shell"],
  ["Review", "#episode-review"],
  ["Script", "#script-review"],
  ["Thumbnail & description", "#publish-kit .publish-main"],
  ["Shorts", "#publish-shorts"],
  ["Titles & tags", "#publish-seo"],
  ["Upload to YouTube", "#publish-youtube"],
  ["On YouTube", "#yt-done"],
];
const pageNav = element("nav", undefined, "page-nav");
pageNav.setAttribute("aria-label", "Sections of this video");
$("creator-result").prepend(pageNav);
const toTop = element("button", "↑ Top", "page-top");
toTop.type = "button";
toTop.setAttribute("aria-label", "Back to the top of the page");
toTop.onclick = () => window.scrollTo({ top: 0, behavior: "smooth" });
document.body.append(toTop);

/** Space the top bar and this bar cover, so a section lands just below them. */
const navOffset = () => (document.querySelector(".topbar")?.offsetHeight || 74) + pageNav.offsetHeight + 12;
const shownSections = () => PAGE_SECTIONS
  .map(([label, selector]) => ({ label, node: document.querySelector(selector) }))
  .filter(({ node }) => node && node.offsetParent !== null && !node.closest("[hidden]"))
  .sort((a, b) => a.node.getBoundingClientRect().top - b.node.getBoundingClientRect().top);

let pageNavKey = "";
function renderPageNav() {
  const visible = !$("creator-result").hidden && $("creator-result").offsetParent !== null;
  const sections = visible ? shownSections() : [];
  toTop.hidden = !visible || window.scrollY < 600;
  const key = sections.map((s) => s.label).join("|");
  if (key !== pageNavKey) {
    pageNavKey = key;
    pageNav.hidden = sections.length < 3;  // a short page needs no map
    pageNav.replaceChildren(...sections.map(({ label, node }) => {
      const chip = element("button", label, "page-nav-chip");
      chip.type = "button";
      chip.onclick = () => {
        if (node.tagName === "DETAILS") node.open = true;  // the script section folds; open it on arrival
        window.scrollTo({ top: node.getBoundingClientRect().top + window.scrollY - navOffset(), behavior: "smooth" });
      };
      return chip;
    }));
  }
  // The section being read: the last one whose top has passed under the bars.
  const line = navOffset() + 8;
  let current = 0;
  sections.forEach(({ node }, i) => { if (node.getBoundingClientRect().top <= line) current = i; });
  [...pageNav.children].forEach((chip, i) => {
    const was = chip.classList.contains("active");
    chip.classList.toggle("active", i === current);
    // On a narrow screen the bar scrolls sideways: keep the current chip in view.
    if (i === current && !was && pageNav.scrollWidth > pageNav.clientWidth)
      pageNav.scrollTo({ left: chip.offsetLeft - (pageNav.clientWidth - chip.offsetWidth) / 2, behavior: "smooth" });
  });
}
window.addEventListener("scroll", () => requestAnimationFrame(renderPageNav), { passive: true });
setInterval(renderPageNav, 1000);  // sections appear and disappear as the video is generated and uploaded
renderPageNav();
