// The page. It only ever writes text with textContent, so nothing in a paper can become code.
const $ = (id) => document.getElementById(id);

function add(parent, tag, text = "", more = {}) {
  const one = document.createElement(tag);
  one.textContent = text;
  Object.assign(one, more);
  return parent.appendChild(one);
}

async function call(path, options) {
  const answer = await fetch(path, options);
  const body = await answer.json().catch(() => ({}));
  if (!answer.ok) throw new Error(typeof body.detail === "string" ? body.detail : "that didn't work");
  return body;
}

const say = (text) => ($("status").textContent = text);
const wait = (seconds) => new Promise((done) => setTimeout(done, seconds * 1000));

async function enter() {
  try {
    const me = await call("/me");
    $("login").hidden = true;
    $("desk").hidden = $("logout").hidden = false;
    const rooms = $("upload").elements.room;
    rooms.replaceChildren(...me.rooms.map((room) => new Option(room)));
    $("upload").hidden = me.rooms.length === 0;
  } catch {
    $("login").hidden = false;
    $("desk").hidden = $("logout").hidden = true;
  }
}

function show(result) {
  const box = $("answer");
  box.replaceChildren();
  box.hidden = false;
  if (result.answer) {
    add(box, "p", result.answer, { className: "words", dir: "auto" });
    for (const quote of result.quotes) {
      const line = add(box, "blockquote", quote.words, { dir: "auto" });
      add(line, "a", ` [${quote.source}]`, { href: `#paper${quote.source}` });
    }
  } else {
    add(box, "p", "I found no answer that I can prove. But these papers come closest:", { className: "words" });
  }
  const list = add(box, "ol");
  result.papers.forEach((paper, place) => {
    const item = add(list, "li", "", { id: `paper${place + 1}` });
    add(item, paper.link ? "a" : "strong", paper.title, { href: paper.link, dir: "auto", rel: "noreferrer" });
    const about = [paper.authors.slice(0, 3).join(", "), paper.journal, paper.year || "", paper.page ? `page ${paper.page}` : ""];
    add(item, "small", about.filter(Boolean).join(" · "));
  });
  add(box, "small", `It took ${result.seconds} seconds.`);
}

$("login").addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    await call("/login", { method: "POST", body: new FormData(event.target) });
    say("");
    await enter();
  } catch (error) {
    say(error.message);
  }
});

$("logout").addEventListener("click", async () => {
  await call("/logout", { method: "POST" });
  $("answer").hidden = true;
  await enter();
});

$("ask").addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = event.target.querySelector("button");
  button.disabled = true;
  $("answer").hidden = true;
  try {
    const text = $("text").value.trim();
    const headers = { "Content-Type": "application/json" };
    const { ticket } = await call("/questions", { method: "POST", headers, body: JSON.stringify({ text }) });
    for (let now = { state: "waiting" }; ; now = await call(`/questions/${ticket}`)) {
      if (now.state === "waiting") {
        const others = now.before_you ? ` ${now.before_you} other questions are waiting.` : "";
        say(`I'm looking through 40,000 papers.${others}`);
        await wait(1);
        continue;
      }
      if (now.state !== "done") throw new Error("Something broke. Please ask again.");
      say("");
      show(now);
      break;
    }
  } catch (error) {
    say(error.message);
  } finally {
    button.disabled = false;
  }
});

$("upload").addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    const { paper, title } = await call("/papers", { method: "POST", body: new FormData(event.target) });
    for (let state = "reading"; state === "reading"; ) {
      say(`Reading "${title}"…`);
      await wait(1);
      ({ state } = await call(`/papers/${paper}`));
      say(state === "ready" ? `"${title}" is ready. Ask it something.` : `"${title}" ${state}`);
    }
  } catch (error) {
    say(error.message);
  }
});

await enter();
