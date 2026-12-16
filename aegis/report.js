(() => {
  "use strict";
  const one = (selector, root = document) => root.querySelector(selector);
  const all = (selector, root = document) => Array.from(root.querySelectorAll(selector));
  const panels = all(".content > [id]");
  const queue = one(".queue");
  const mobile = matchMedia("(max-width: 850px)");
  const compact = () => { queue.open = !mobile.matches; };
  compact();
  mobile.addEventListener("change", compact);
  const search = one(".search input");
  const exports = one(".exports");
  const toast = one(".toast");
  let timer;
  function notify(message) {
    clearTimeout(timer);
    toast.hidden = false;
    toast.textContent = message;
    timer = setTimeout(() => { toast.hidden = true; }, 3000);
  }

  function filter(panel) {
    const menu = one("select", panel);
    const rows = all(".asset", panel);
    for (const row of rows) row.hidden = !!menu.value && row.dataset.kind !== menu.value;
    one(".empty", panel).hidden = rows.some(row => !row.hidden);
  }

  function view(panel, mode) {
    if (!all("[data-view]",panel).some(part => part.dataset.view === mode)) mode = "deployments";
    for (const part of all("[data-view]",panel)) part.hidden = part.dataset.view !== mode;
    for (const button of all("[data-mode]",panel)) {
      button.setAttribute("aria-pressed", String(button.dataset.mode === mode));
    }
  }

  function route(move) {
    const [key, mode, asset] = location.hash.slice(1).split("/");
    const panel = panels.find(item => item.id === key) || panels[0];
    if (!panel) return;
    panels.forEach(item => { item.hidden = item !== panel; });
    all("aside a").forEach(link => link.setAttribute("aria-current", String(link.hash === "#" + panel.id)));
    exports.open = false;
    if (mobile.matches) queue.open = false;
    if (panel.dataset.repair) view(panel, mode);
    const row = all(".asset",panel).find(item => item.dataset.asset === asset);
    if (row) {
      one("select",panel).value = "";
      filter(panel);
      row.open = true;
      one("summary",row).focus({preventScroll:true});
      row.scrollIntoView({block:"center"});
    } else if (move) {
      const title = one("h2",panel);
      title.tabIndex = -1;
      title.focus({preventScroll:true});
      window.scrollTo(0,0);
    }
  }

  for (const panel of all("article")) {
    one("select",panel).onchange = () => filter(panel);
    for (const button of all("[data-mode]",panel)) {
      button.onclick = () => {
        const mode = button.dataset.mode;
        if (mode === "priority") location.hash = "priority";
        else {
          history.pushState(null,"","#" + panel.id + "/" + mode);
          view(panel,mode);
        }
      };
    }
  }
  all("[data-jump]").forEach(link => { link.hash += "/deployments/" + link.dataset.jump; });
  window.addEventListener("hashchange", () => route(true));
  for (const link of all("aside a")) {
    link.onclick = () => {
      if (link.hash === location.hash) route(true);
    };
  }

  function find() {
    const text = search.value.trim().toLowerCase();
    const links = all("[data-find]");
    for (const link of links) link.hidden = !link.dataset.find.toLowerCase().includes(text);
    one(".nohits").hidden = links.some(link => !link.hidden);
  }
  search.oninput = find;
  search.onkeydown = event => {
    if (event.key === "Enter") one("[data-find]:not([hidden])")?.click();
  };
  document.addEventListener("keydown", event => {
    if (event.key === "/" && event.target !== search && !event.metaKey && !event.ctrlKey) {
      event.preventDefault();
      queue.open = true;
      search.focus();
      search.select();
    } else if (event.key === "Escape") {
      exports.open = false;
      search.value = "";
      find();
      if (mobile.matches) queue.open = false;
    }
  });
  document.addEventListener("click", async event => {
    if (!exports.contains(event.target) || event.target.closest(".exports a")) exports.open = false;
    const button = event.target.closest("[data-copy]");
    if (!button) return;
    const text = button.previousElementSibling;
    try {
      await navigator.clipboard.writeText(text.textContent);
      notify("Copied");
    } catch {
      const range = document.createRange();
      range.selectNodeContents(text);
      const selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      notify("Text selected. Use your device’s copy command.");
    }
  });

  // This chart is a local preview. The underlying ledger and links never change.
  const chart = one(".chart");
  const choices = all(".choices input");
  function simulate() {
    const ranked = all("[data-base]",chart).map(el => {
      const key = el.dataset.key;
      const total = choices.filter(c => c.checked && c.dataset.target === key)
        .reduce((v,c) => v + Number(c.dataset.delta), Number(el.dataset.base));
      return {el, key, score:Math.round(total * 100) / 100};
    });
    ranked.sort((a,b) => b.score - a.score || (a.key < b.key ? -1 : 1));
    const first = ranked[0];
    for (const {el,score} of ranked) {
      one("i",el).style.width = 100*score/(first.score || 1) + "%";
      one("output",el).textContent = score;
      chart.appendChild(el);
    }
    const count = choices.filter(c => c.checked).length;
    chart.nextElementSibling.textContent = (count ? "Preview · " + count + " selected · " : "Current evidence · ") +
      (first?.score ? first.key + " leads with " + first.score + " points" : "No actionable repairs");
    one("[data-reset]").disabled = !count;
  }
  choices.forEach(choice => {
    choice.onchange = () => {
      if (choice.checked) {
        for (const other of choices) {
          if (other !== choice && other.dataset.target === choice.dataset.target &&
              other.dataset.for === choice.dataset.for) other.checked = false;
        }
      }
      simulate();
    };
  });
  one("[data-reset]").onclick = () => {
    choices.forEach(choice => { choice.checked = false; });
    simulate();
  };
  simulate();
  find();
  route(false);
  document.documentElement.classList.add("enhanced");
})();
