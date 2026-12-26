"use strict";
// One function per screen. The address after # says which one:
//   #/                      library         #/ask/book:<id>            ask a book (or shelf:<name>, or nothing for all)
//   #/book/<id>             one book        #/book/<id>/<n>            reader card of chapter n
//   #/book/<id>/<n>/condensed, /source/<§>, /ask                      deeper into the same chapter

const view = document.getElementById("view");
const COLOURS = ["#3346C9", "#0F766E", "#B45309", "#9D174D", "#4C1D95", "#1F4E79"];
const talks = new Map();  // questions and answers of this visit, by what was asked
let shown = "";           // what the screen was drawn from, so waiting does not redraw it for nothing

// ---- Small helpers ----
function el(tag, props = {}, ...children) {
  const { dataset, style, ...rest } = props;
  const node = Object.assign(document.createElement(tag), rest);
  if (style) Object.assign(node.style, style);
  node.append(...children.flat(Infinity).filter(child => child !== null && child !== undefined && child !== false));
  return node;
}
const link = (href, text, className = "") => el("a", { href, className }, text);
const badge = (text, kind = "") => el("span", { className: "badge " + kind }, text);
const plural = (n, word) => n + " " + word + (n === 1 ? "" : "s");
const pages = (unit, first, last) => unit + " " + first + (last !== first ? "-" + last : "");
const minutes = words => Math.max(1, Math.round(words / 200));

const API = "/api/v1";
let refreshing = null;  // several requests can wait for the same new token
async function call(path, options, again = true) {
  let response;
  try { response = await fetch(API + path, options); } catch { throw new Error("bookSum is not answering. Check that it is running, then try again."); }
  if (response.status === 401) {
    refreshing ??= fetch(API + "/auth/refresh", { method: "POST" }).finally(() => { refreshing = null; });
    if (again && (await refreshing).ok) return call(path, options, false);
    return signIn();
  }
  if (response.status === 204) return null;
  const data = await response.json();
  if (!response.ok) throw new Error(data.message);
  return data;
}
function signIn() {
  sessionStorage.setItem("place", location.hash);  // come back to this screen
  location.href = API + "/auth/login";
  return new Promise(() => {});  // the browser is leaving this page
}
const send = (method, path, body) => call(path, { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
async function allBooks() {
  const books = [];
  let page;
  do { page = await call("/library?limit=100&offset=" + books.length); books.push(...page.items); } while (page.items.length && books.length < page.total);
  return books;
}

function cover(book, big = false) {
  return el("div", { className: big ? "cover big" : "cover", style: { background: COLOURS[parseInt(book.id.slice(0, 6), 16) % COLOURS.length] } },
    book.title.split(/\s+/).slice(0, big ? 8 : 4).join(" "));
}
function progress(done, total) {
  return el("div", { className: "bar", role: "progressbar", ariaValueNow: done, ariaValueMax: total, ariaLabel: "Cards read" },
    el("i", { style: { width: (total ? done / total * 100 : 0) + "%" } }));
}
function makingNote(book) {
  if (!book.making) return null;
  if (!book.making.error) return el("p", { className: "note" }, badge("Processing", "amber"), " " + book.making.step + "." + (book.status === "ready" ? " You can already ask this book." : ""));
  const again = el("button", { className: "button quiet", onclick: () => call("/books/" + book.id + "/jobs", { method: "POST" }).then(show) }, "Try again");
  return el("div", { className: "error" }, el("p", {}, book.making.error), again);
}

// ---- Library ----
async function libraryScreen() {
  const [items, quote] = await Promise.all([allBooks(), call("/quote-of-the-day")]), hour = new Date().getHours();
  const shelves = [...new Set(items.map(item => item.shelf))];
  const form = addForm(shelves);
  const open = () => { form.hidden = !form.hidden; if (!form.hidden) form.scrollIntoView({ block: "nearest" }); };
  return {
    title: "Library", wide: true, waiting: items.some(book => book.making?.step), from: [items, quote],
    parts: () => [
      el("p", { className: "muted" }, hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening"),
      el("div", { className: "row" }, el("h1", { className: "grow" }, "Your library"), el("button", { className: "button", onclick: open }, "+ Add book")),
      form,
      quote && el("section", { className: "card day" }, el("h2", { className: "label" }, "Quote of the day"), el("blockquote", {}, "“" + quote.text + "”"),
        link(`#/book/${quote.book_id}/${quote.number}/source/${quote.place}`, quote.title + " · " + quote.chapter)),
      shelves.map(shelf => {
        const inside = items.filter(item => item.shelf === shelf);
        return el("section", {}, el("div", { className: "row shelf" }, el("h2", { className: "grow" }, shelf), el("span", { className: "muted" }, plural(inside.length, "book")),
          link("#/ask/shelf:" + encodeURIComponent(shelf), "Ask this shelf")), el("div", { className: "books" }, inside.map(bookRow)));
      }),
      el("button", { className: "add-tile", onclick: open }, "+ " + (items.length ? "Add your next book" : "Add your first book"), el("small", {}, "PDF, EPUB, TXT or Markdown, up to 25 MB")),
    ],
  };
}
function bookRow(book) {
  const about = [book.author, book.cards_ready ? plural(book.cards, "reader card") : book.pages > 0 && pages(book.unit + "s", 1, book.pages), book.cards_ready && "~" + book.minutes + " min"];
  return el("a", { className: "card book", href: "#/book/" + book.id }, cover(book), el("div", {},
    el("h3", {}, book.title), el("p", { className: "muted" }, about.filter(Boolean).join(" · ")),
    book.making?.error ? badge(book.status === "failed" ? "Could not be read" : "Cards not finished") : book.making ? [badge("Processing", "amber"), el("p", { className: "muted" }, book.making.step)]
      : [progress(book.cards_done, book.cards), el("p", { className: "muted" }, book.cards_done + " of " + book.cards + " cards read")]));
}
function addForm(shelves) {
  const file = el("input", { type: "file", accept: ".pdf,.epub,.txt,.md,.markdown", required: true });
  const shelf = el("input", { type: "text", maxLength: 60, placeholder: "My books" });
  shelf.setAttribute("list", "shelf-names");
  const button = el("button", { className: "button" }, "Add to shelf"), error = el("p", { className: "error", role: "alert", hidden: true });
  const form = el("form", { className: "card", id: "add", hidden: true, onsubmit: async event => {
    event.preventDefault();
    button.disabled = true;
    error.hidden = true;
    try {
      const body = new FormData();
      body.append("file", file.files[0]);
      body.append("shelf", shelf.value);
      await call("/books", { method: "POST", body });
      form.hidden = true;
      await show();
    } catch (err) { error.textContent = err.message; error.hidden = false; } finally { button.disabled = false; }
  } }, el("div", { className: "row" }, el("label", { className: "grow" }, "Book file", file), el("label", { className: "grow" }, "Shelf", shelf), button),
    el("p", { className: "muted" }, "Choose or drop a file. Type a new name to start a new shelf."), error, names(shelves));
  form.ondragover = event => event.preventDefault();
  form.ondrop = event => { event.preventDefault(); if (event.dataTransfer.files.length) file.files = event.dataTransfer.files; };
  return form;
}
const names = shelves => el("datalist", { id: "shelf-names" }, shelves.map(name => el("option", { value: name })));

// ---- One book ----
async function bookScreen(id) {
  const book = await call("/books/" + id);
  if (book.status !== "ready") return { title: book.title, waiting: book.making?.step, from: book, parts: () => [link("#/", "← Library"), el("h1", {}, book.title), makingNote(book), manage(book)] };
  const { overview, cards } = book, next = cards.find(card => !card.done), done = cards.filter(card => card.done).length;
  return {
    title: book.title, waiting: book.making?.step, from: book,
    parts: () => [
      link("#/", "← Library"),
      el("div", { className: "book-head" }, cover(book, true), el("div", {}, el("h1", {}, book.title), overview?.author && el("p", {}, overview.author),
        el("p", { className: "muted" }, overview ? plural(cards.length, "reader card") + " · ~" + cards.reduce((sum, card) => sum + card.minutes, 0) + " min total" : pages(book.unit + "s", 1, book.pages)))),
      makingNote(book),
      el("div", { className: "row" }, next && link(`#/book/${id}/${next.number}`, done ? "Continue reading" : "Start reading", "button"), link("#/ask/book:" + id, "Ask this book", "button quiet")),
      overview && [
        el("section", { className: "card" }, el("h2", {}, "The book in one paragraph"), el("p", { className: "text" }, overview.paragraph)),
        el("section", { className: "card" }, el("h2", {}, "Big " + overview.ideas.length + " ideas"), el("ol", { className: "ideas" }, overview.ideas.map(idea => el("li", {}, idea)))),
      ],
      cards.length > 0 && el("section", { className: "card" }, el("div", { className: "row" }, el("h2", { className: "grow" }, "Chapters"), el("span", { className: "muted" }, done + " of " + cards.length + " read")),
        progress(done, cards.length),
        el("ol", { className: "chapters" }, cards.map(card => el("li", {}, link(`#/book/${id}/${card.number}`, [el("span", { className: "count" }, String(card.number)),
          el("span", { className: "grow" }, card.chapter), card.done ? badge("✓ Read", "green") : card === next ? badge("Next", "blue") : badge(card.minutes + " min")]))))),
      el("details", { className: "card" }, el("summary", {}, "Longer summary"), el("div", { className: "text" }, book.summary),
        book.chapters.map(part => el("details", {}, el("summary", {}, part.chapter + " · " + pages(book.unit, part.page, part.last_page)), el("div", { className: "text" }, part.text)))),
      manage(book),
    ],
  };
}
function manage(book) {
  const shelf = el("input", { type: "text", maxLength: 60, required: true, value: book.shelf }), error = el("p", { className: "error", hidden: true });
  const tell = err => { error.textContent = err.message; error.hidden = false; };
  const move = el("form", { className: "row", onsubmit: event => { event.preventDefault(); send("PATCH", "/books/" + book.id, { shelf: shelf.value }).then(() => go("#/")).catch(tell); } },
    el("label", { className: "grow" }, "Shelf", shelf), el("button", { className: "button quiet" }, "Move"));
  const remove = el("button", { className: "button quiet danger", type: "button", onclick: () => {
    if (remove.textContent === "Remove book") remove.textContent = "Click again to remove for good";
    else call("/books/" + book.id, { method: "DELETE" }).then(() => go("#/")).catch(tell);
  } }, "Remove book");
  move.append(remove);
  return el("details", { className: "card" }, el("summary", {}, "Manage book"), move, error);
}

// ---- One chapter: card, condensed, source, ask ----
async function chapter(id, number) {
  const [book, card] = await Promise.all([call("/books/" + id), call(`/books/${id}/cards/${number}`)]);
  const here = `#/book/${id}/${number}`, at = book.cards.findIndex(other => other.number === card.number);
  return { book, card, here, next: book.cards[at + 1], place: "Ch. " + number + (book.overview ? " of " + book.cards.length : "") };
}
async function cardScreen(id, number) {
  const { book, card, here, next, place } = await chapter(id, number), { diagram, quote, ...text } = card.card;
  const error = el("p", { className: "error", role: "alert", hidden: true });
  const save = () => send("PATCH", `/books/${id}/cards/${number}`, { done: card.done, ticked: card.ticked }).then(() => { error.hidden = true; })
    .catch(err => { error.textContent = err.message; error.hidden = false; });
  const done = el("button", { className: "button quiet", onclick: () => { card.done = !card.done; mark(); save(); } });
  const mark = () => { done.textContent = card.done ? "✓ Read" : "✓ Mark done"; done.ariaPressed = card.done; };
  mark();
  return {
    title: card.chapter, from: card,
    parts: () => [
      el("div", { className: "row" }, link("#/book/" + id, "← " + book.title, "grow"), el("span", { className: "muted" }, `${place} · ${card.minutes}-min read`)),
      el("p", { className: "label" }, pages(book.unit, card.page, card.last_page)), el("h1", {}, card.chapter), el("p", { className: "one-line" }, text.one_line),
      diagram && el("section", { className: "card" }, el("h2", {}, diagram.title),
        el(diagram.kind === "steps" ? "ol" : "ul", { className: "diagram " + diagram.kind }, diagram.items.map(item => el("li", {}, el("b", {}, item.label), el("small", {}, item.detail)))),
        el("p", { className: "muted" }, "Concept diagram generated from the chapter")),
      text.ideas.length > 0 && el("section", { className: "card" }, el("h2", {}, "Key ideas"), el("ol", { className: "ideas" }, text.ideas.map(idea => el("li", {}, idea)))),
      quote && el("section", { className: "card quote" }, el("blockquote", {}, "“" + quote.text + "”"),
        el("p", { className: "row" }, badge("✓ Word for word", "green"), link(`${here}/source/${quote.number}`, "See in context"))),
      el("section", { className: "card" }, el("h2", {}, "Try this week"), text.actions.map((action, i) => {
        const box = el("input", { type: "checkbox", checked: card.ticked.includes(i), onchange: () => { card.ticked = box.checked ? [...card.ticked, i] : card.ticked.filter(j => j !== i); save(); } });
        return el("label", { className: "tick" }, box, el("span", {}, action));
      })),
      text.question && el("section", { className: "card" }, el("h2", {}, "Quick check"), el("p", {}, text.question),
        el("details", {}, el("summary", {}, "Show answer"), el("p", {}, text.answer))),
      error,
      el("div", { className: "actions" }, link(here + "/condensed", `View more · condensed chapter (~${share(card)}%)`, "button"), link(here + "/ask", "Ask this chapter", "button quiet"),
        link(here + "/source/1", "Read source", "button quiet"), done, next && link(`#/book/${id}/${next.number}`, `Next: Ch. ${next.number} →`, "button quiet")),
    ],
  };
}
const share = card => Math.round(card.condensed_words / card.source_words * 100);
function figure(item, unit) {
  const src = API + "/figures/" + item.id;
  // a picture loaded late can find the token expired: get a new one and try once more
  const image = el("img", { src, alt: item.caption || "Figure from the book", loading: "lazy", onerror: () => { image.onerror = null; call("/auth/me").then(() => { image.src = src + "?again"; }); } });
  return el("figure", {}, image, el("figcaption", {}, [item.caption, pages(unit, item.page, item.page)].filter(Boolean).join(" · ")));
}

async function condensedScreen(id, number) {
  const { book, card, here } = await chapter(id, number), left = [...card.figures];
  return {
    title: card.chapter, from: card,
    parts: () => [
      link(here, "← Back to card"),
      el("p", { className: "label" }, `Condensed · ~${share(card)}% · ${minutes(card.condensed_words)} min`), el("h1", {}, card.chapter),
      el("article", { className: "card reading" }, card.condensed.map((part, i) => {
        const last = i === card.condensed.length - 1;
        const mine = left.splice(0, left.findLastIndex(item => last || item.number <= part.last) + 1);
        return [el("h2", {}, part.heading), el("p", { className: "text" }, part.text), mine.map(item => figure(item, book.unit)),
          link(`${here}/source/${part.first}-${part.last}`, "Source §" + (part.first === part.last ? part.first : part.first + "-" + part.last), "source-link")];
      })),
      el("div", { className: "actions" }, link(here, "Back to card", "button"), link(here + "/source/1", "Read full source", "button quiet"), link(here + "/ask", "Ask this chapter", "button quiet")),
    ],
  };
}
const unwrap = text => text.replace(/([^\n]{45,})\n(?!\n)/g, "$1 ");  // the book's line ends, except after short lines such as headings
async function sourceScreen(id, number, range = "1") {
  const { book, card, here } = await chapter(id, number), [first, last = first] = range.split("-").map(Number);
  return {
    title: card.chapter, from: [card, range], scrollTo: range === "1" ? null : "#p" + first,
    parts: () => [
      link(here, "← Back to card"), el("p", { className: "label" }, "Original text · " + pages(book.unit, card.page, card.last_page)), el("h1", {}, card.chapter),
      el("article", { className: "card reading" }, card.source.map((part, i) => {
        const n = i + 1, marked = range !== "1" && n >= first && n <= last;
        return [el("div", { id: "p" + n, className: marked ? "passage marked" : "passage" }, el("span", { className: "muted" }, "§" + n + " · " + pages(book.unit, part.page, part.page)), el("p", { className: "text" }, unwrap(part.text))),
          card.figures.filter(item => item.number === n).map(item => figure(item, book.unit))];
      })),
    ],
  };
}

// ---- Questions ----
async function askChapterScreen(id, number) {
  const { card, here } = await chapter(id, number);
  return { title: "Ask " + card.chapter, from: here, parts: () => [link(here, "← Back to card"), el("p", { className: "label" }, "Ask this chapter"), el("h1", {}, card.chapter),
    talk(here, () => ({ book_id: id, chapter: card.number }), here + "/source/")] };
}
async function askScreen(scope = "") {
  const books = (await allBooks()).filter(book => book.status === "ready"), group = (label, options) => el("optgroup", { label }, options);
  const option = (text, value) => el("option", { value, selected: value === scope }, text);
  const choice = el("select", { onchange: () => go("#/ask/" + choice.value.replace(/:(.*)/, (_, name) => ":" + encodeURIComponent(name))) }, option("All books", ""),
    group("One shelf", [...new Set(books.map(book => book.shelf))].map(name => option(name, "shelf:" + name))),
    group("One book", books.map(book => option(book.title, "book:" + book.id))));
  return { title: "Ask", from: [scope, books.length], parts: () => [el("h1", {}, "Ask your books"),
    books.length ? [el("label", {}, "Answer from", choice), talk(scope, () => { const [kind, ...name] = scope.split(":"); return kind ? { [kind === "book" ? "book_id" : kind]: name.join(":") } : {}; })]
      : el("p", {}, "Add a book first. ", link("#/", "Open the library"))] };
}
function talk(key, about, sourceLink) {
  if (!talks.has(key)) talks.set(key, el("div", { ariaLive: "polite" }));
  const answers = talks.get(key), go = el("button", { className: "button" }, "Ask");
  const input = el("textarea", { rows: 2, maxLength: 2000, required: true, placeholder: sourceLink ? "What is the main example?" : "Summarise chapter 2, or: where is the lighthouse mentioned?" });
  input.onkeydown = event => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); form.requestSubmit(); } };
  const form = el("form", { className: "card ask", onsubmit: async event => {
    event.preventDefault();
    const question = input.value.trim();
    if (!question || go.disabled) return;
    go.disabled = true;
    const box = el("section", { className: "card" }, el("h2", {}, question), el("p", { className: "muted" }, "Looking it up…"));
    answers.prepend(box);
    try {
      const data = await send("POST", "/ai/questions", { question, ...about() });
      box.lastChild.replaceWith(...reply(data, sourceLink));
      input.value = "";
    } catch (err) { box.lastChild.replaceWith(el("p", { className: "error" }, err.message)); } finally { go.disabled = false; }
  } }, el("label", {}, "Question", input), go);
  return [form, answers];
}
function reply(data, sourceLink) {
  const parts = sourceLink ? data.answer.split(/(§\s*\d+(?:\s*[-–]\s*§?\s*\d+)?)/).map((part, i) => i % 2 ? link(sourceLink + part.match(/\d+/g).join("-"), part) : part) : [data.answer];
  const checked = data.doubts && !data.doubts.length;
  return [el("div", { className: "text" }, parts),
    data.doubts && el("p", { className: checked ? "" : "note" }, checked ? badge("✓ Checked against the book", "green") : [badge("Check this", "amber"), " The text found does not clearly back up: “" + data.doubts.join("” “") + "”"]),
    data.sources.length > 0 && el("details", {}, el("summary", {}, `See the text used (${data.sources.length})`), data.sources.map(source => [
      el("strong", {}, [source.number && "§" + source.number, source.title, pages(source.unit, source.page, source.last_page), source.chapter, source.kind === "summary" && "summary"].filter(Boolean).join(" · ")),
      el("blockquote", {}, source.text)]))].filter(Boolean);
}

// ---- Which screen ----
const go = hash => { if (location.hash === hash) show(); else location.hash = hash; };

function screen() {
  const [name, id, number, part, place] = location.hash.replace(/^#\/?/, "").split("/").map(decodeURIComponent);
  if (name === "ask") return askScreen(id);
  if (name !== "book") return libraryScreen();
  if (!number) return bookScreen(id);
  return { condensed: condensedScreen, source: sourceScreen, ask: askChapterScreen }[part]?.(id, number, place) || cardScreen(id, number);
}
let timer, visit = 0;
async function show(event) {
  clearTimeout(timer);
  const mine = ++visit, moved = event?.type === "hashchange";
  if (moved) shown = "";
  let found;
  try { found = await screen(); }
  catch (err) { found = { title: "bookSum", from: err.message, parts: () => [link("#/", "← Library"), el("p", { className: "error", role: "alert" }, err.message)] }; }
  if (mine !== visit) return;  // another screen was opened meanwhile
  const from = JSON.stringify(found.from), busy = view.querySelector("details[open], #add:not([hidden])");
  if (from !== shown && !(busy && shown)) {
    shown = from;
    document.title = found.title + " · bookSum";
    view.className = found.wide ? "wide" : "";
    view.replaceChildren(...found.parts().flat(Infinity).filter(Boolean));
    for (const item of document.querySelectorAll("nav a[href^='./']")) item.ariaCurrent = item.hash.startsWith("#/ask") === location.hash.startsWith("#/ask") ? "page" : null;
    if (moved) { scrollTo(0, 0); view.focus({ preventScroll: true }); }
    if (found.scrollTo) view.querySelector(found.scrollTo)?.scrollIntoView({ block: "center" });
  }
  if (found.waiting) timer = setTimeout(show, 3000);
}
document.getElementById("sign-out").onclick = () => call("/auth/logout", { method: "POST" }).then(signIn);
addEventListener("hashchange", show);
if (sessionStorage.getItem("place") && !location.hash) history.replaceState(null, "", sessionStorage.getItem("place"));
sessionStorage.removeItem("place");
show();
