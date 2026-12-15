"use strict";
const $ = (id) => document.getElementById(id);
const dialog = document.querySelector("dialog");
const icons = {
  external: "M6 6h12v12M18 6 5 19",
  git: "M9 21v-3q0-2 1-2c-5-.6-7-3-7-7q0-2 2-4L5 2q2 0 4 1.4a12 12 0 0 1 6 0Q17 2 19 2l-.1 3Q21 7 21 9q0 6-7 7 1 0 1 2v3M9 19q-4 1-5-1l-2-2",
  repo: "M5 18V5a2 2 0 0 1 2-2h12v18H7a2 2 0 0 1 0-4h12M9 7h5",
  tag: "M3 3h9l9 9-9 9-9-9zM8 8h.1",
  commit: "M2 12h5m10 0h5M7 12a5 5 0 1 1 10 0 5 5 0 1 1-10 0",
  shield: "M12 2 3.5 6v5Q4 18 12 22q8-4 8.5-11V6ZM8 12l3 3 5-6",
  scan: "M3 8V4h5m8 0h5v4M3 16v4h5m8 0h5v-4M2 12h20",
  play: "M6 4v16l13-8Z",
  flask: "M9 3h6M10 3v7L4 20q0 1 2 1h12q2 0 2-1l-6-10V3M8 14h8",
  close: "m6 6 12 12M6 18 18 6",
  arrow: "m9 6 6 6-6 6",
  options:
    "M3 6h8m4 0h6M3 12h2m4 0h12M3 18h10m4 0h4M11 4h4v4h-4zM5 10h4v4H5zM13 16h4v4h-4z",
  retry: "M4 10a8 8 0 1 1 2 8M4 4v6h6M12 8v4l3 2",
  sections: "M3 4h18v5H3zM3 13h7v7H3zM14 13h7v7h-7z",
  rank: "M4 6h10M4 12h7M4 18h4M18 4v16m-4-4 4 4 4-4",
  aliases:
    "M10 14a5 5 0 0 0 7 0l3-3a5 5 0 0 0-7-7l-2 2m3 4a5 5 0 0 0-7 0l-3 3a5 5 0 0 0 7 7l2-2",
  copy: "M9 9h11v12H9zM5 15H3V3h11v2",
  download: "M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5",
};
function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS(svg.namespaceURI, "path");
  for (const [k, v] of Object.entries({
    d: icons[name],
    fill: name === "play" ? "currentColor" : "none",
    stroke: "currentColor",
    "stroke-width": "1.75",
    "stroke-linecap": "round",
    "stroke-linejoin": "round",
  }))
    path.setAttribute(k, v);
  svg.append(path);
  return svg;
}
document
  .querySelectorAll("[data-icon]")
  .forEach((n) => n.append(icon(n.dataset.icon)));
function el(tag, cls, ...children) {
  const node = document.createElement(tag);
  node.className = cls;
  node.append(...children);
  return node;
}
function button(label, action, cls = "button") {
  const node = el("button", cls, label);
  node.onclick = action;
  return node;
}
const families = {
  "click-mutex-option-groups": [
    "Option groups",
    "click.Option",
    "options",
    "Mutually exclusive options",
    "Group related flags so only one can be used at a time. Require a selection when the command needs one.",
  ],
  "click-prompt-retry-limit": [
    "Prompt retries",
    "click.prompt",
    "retry",
    "Prompt retry limit",
    "Limit invalid inputs and confirmation mismatches. Stop prompting when the last attempt fails.",
  ],
  "click-group-help-sections": [
    "Help sections",
    "click.Group",
    "sections",
    "Command help sections",
    "Organize visible commands under ordered headings and keep their descriptions aligned.",
  ],
  "click-completion-ranking": [
    "Completion ranking",
    "ShellComplete",
    "rank",
    "Shell completion ranking",
    "Show higher-priority suggestions first while keeping tied items in their original order.",
  ],
  "click-choice-aliases": [
    "Choice aliases",
    "click.Choice",
    "aliases",
    "Choice aliases",
    "Accept shorthand inputs like j for json while keeping the original choices in help and error messages.",
  ],
};
const tabs = [...document.querySelectorAll('[role="tab"]')];
const results = new Map();
let tasks = [],
  current,
  tab = "overview",
  ready = false,
  busy = false;
const family = (t) => families[t.task_id];
let recipes = [];
const made = new Map();
function showComposer() {
  const editor = el("div", "editor");
  function field(label, key, labels) {
    const input = el("select", "");
    input.id = "choose-" + key;
    for (const v of new Set(recipes.map((r) => r[key])))
      input.add(new Option(labels[v], v));
    editor.append(el("label", "", label, input));
    return input;
  }
  const target = field("1. Input", "target", {
    option: "Repeated option · multiple=True",
    argument: "Positional argument · nargs=-1",
  });
  const transform = field("2. Transform", "transform", {
    unique: "Keep first occurrence",
    compact: "Merge adjacent repeats",
    reverse: "Reverse order",
  });
  const guard = field("3. Validate", "guard", {
    min_items: "Minimum count",
    max_items: "Maximum count",
    group_size: "Complete groups",
    max_total: "Maximum sum",
    max_span: "Maximum range",
  });
  const preview = el("div", "preview");
  const chosen = () =>
    recipes.find(
      (r) =>
        r.target === target.value &&
        r.transform === transform.value &&
        r.guard === guard.value,
    );
  function update() {
    const r = chosen();
    preview.replaceChildren(
      el("b", "", "Generated behavior"),
      el("p", "", r.effect + ". Then " + r.rule + " for nonempty inputs."),
      el("code", "", r.task_id),
    );
  }
  editor.onchange = update;
  update();
  const create = button(
    "Generate & test",
    () => {
      dialog.close();
      generate(chosen());
    },
    "button primary",
  );
  create.id = "build";
  create.prepend(icon("play"));
  showDialog(
    "Compose a new task",
    el(
      "p",
      "",
      "Combine two rules for Click 8.5.1. The factory builds the instruction, reference patch and tests, then checks the original and patched code with pytest.",
    ),
    editor,
    preview,
    create,
  );
}
$("compose").onclick = showComposer;
function addCustom(recipe, payload) {
  const id = recipe.task_id;
  made.set(id, { ...recipe, composed: true, edge_case: payload.edge_case });
  $("created").hidden = false;
  $("custom").replaceChildren(
    ...[...made.values()].reverse().map((t) => {
      const b = button("", () => select(t), "choice");
      b.append(
        icon("options"),
        el(
          "span",
          "",
          t.target === "argument" ? "Positional argument" : "Repeated option",
          el("small", "", t.transform + " / " + t.guard.replaceAll("_", " ")),
        ),
      );
      b.dataset.task = t.task_id;
      return b;
    }),
  );
  select(made.get(id));
}
const active = () => results.get(current.task_id);
const resultKey = (t) => results.get(t.task_id)?.show;
const data = () => (resultKey(current) ? active().data : current);
function showDialog(title, ...content) {
  $("dialogTitle").textContent = title;
  $("body").replaceChildren(...content);
  dialog.showModal();
  dialog.scrollTop = 0;
}
$("close").onclick = () => dialog.close();
$("guide").onclick = () =>
  showDialog(
    "Run guide",
    el("h3", "", "1. Choose a family"),
    el(
      "p",
      "",
      "Pick a sample or use Compose task to combine an input, a transformation and a rule. Each combination generates a distinct Click task. Open Tests to compare individual outcomes.",
    ),
    el("h3", "", "2. Generate a task"),
    el(
      "p",
      "",
      "With a clean Click checkout, run pytest on the original code and again after applying the patch. Download the ZIP for Harbor. Live results stay in this tab until reload.",
    ),
    el("h3", "", "3. Test a deliberate mistake"),
    el(
      "p",
      "",
      "Mutation test breaks one rule in a temporary copy. A valid catch needs a failing feature test and passing regressions.",
    ),
    el("h3", "", "4. Verify the archive"),
    el(
      "p",
      "",
      "Verify batch checks five recorded packages against ten Docker trials. It reads saved evidence without starting Docker. Use the CLI for fresh Harbor runs.",
    ),
    el(
      "p",
      "",
      "The server allows six actions per minute. Only one generation or mutation can run at once.",
    ),
  );
function portfolio() {
  showDialog(
    "Archived portfolio",
    el("p", "", "Harbor 0.25.0 · Click 8.5.1 · " + $("sha").textContent),
    ...tasks.map((t) => {
      const row = button(
        "",
        () => {
          dialog.close();
          select(t, true);
        },
        "choice",
      );
      row.append(
        icon(family(t)[2]),
        el(
          "span",
          "",
          family(t)[3],
          el(
            "small",
            "",
            t.fail_to_pass.length +
              " features · " +
              t.pass_to_pass.length +
              " regressions",
          ),
        ),
        icon("arrow"),
      );
      return row;
    }),
  );
}
$("portfolio").onclick = portfolio;
function controls() {
  for (const id of ["generate", "mutate", "inspect", "compose"])
    $(id).disabled = busy || !ready;
  $("verify").disabled = busy;
  $("portfolio").disabled = busy || !tasks.length;
  document.querySelectorAll(".choice").forEach((n) => (n.disabled = busy));
}
function select(t, archived = false) {
  current = t;
  if (archived && active()) active().show = false;
  [...$("choices").children].forEach((n, i) =>
    n.setAttribute("aria-pressed", String(tasks[i] === t)),
  );
  [...$("custom").children].forEach((n) =>
    n.setAttribute("aria-pressed", String(n.dataset.task === t.task_id)),
  );
  if (t.composed) {
    $("number").textContent = "COMPOSED / CLICK." + t.target.toUpperCase();
    $("title").textContent =
      t.transform[0].toUpperCase() +
      t.transform.slice(1) +
      " values · " +
      t.guard.replaceAll("_", " ");
    $("description").textContent =
      t.effect + ". Then " + t.rule + " for nonempty inputs.";
    render("overview");
    return;
  }
  const list = $("choices"),
    selected = list.children[tasks.indexOf(t)];
  if (list.scrollWidth > list.clientWidth)
    list.scrollLeft +=
      selected.getBoundingClientRect().left - list.getBoundingClientRect().left;
  $("number").textContent =
    "TASK " +
    String(tasks.indexOf(t) + 1).padStart(2, "0") +
    " / " +
    String(tasks.length).padStart(2, "0");
  $("title").textContent = family(t)[3];
  $("description").textContent = family(t)[4];
  $("total").textContent = t.fail_to_pass.length + t.pass_to_pass.length;
  render("overview");
}
function meter(score, key) {
  const passed = score[key + "_passed"],
    total = score[key + "_total"];
  const bars = el("div", "meter");
  bars.setAttribute("aria-hidden", "true");
  for (let i = 0; i < total; i++)
    bars.append(el("span", i < passed ? "pass" : ""));
  return el("div", "row", bars, el("small", "", passed + "/" + total));
}
function scoreRow(name, score) {
  return el(
    "div",
    "score",
    el("b", "", name),
    meter(score, "feature"),
    meter(score, "regression"),
    el("strong", "", Number(score.reward).toFixed(1)),
  );
}
function snippet(parent, title, raw, diff = false) {
  const copy = button(
    "Copy",
    async () => {
      try {
        await navigator.clipboard.writeText(raw);
        copy.textContent = "Copied";
      } catch {
        copy.textContent = "Select text to copy";
      }
      setTimeout(() => copy.replaceChildren(icon("copy"), "Copy"), 1800);
    },
    "copy",
  );
  copy.prepend(icon("copy"));
  const code = el("pre", "");
  if (diff) {
    for (const line of raw.split("\n"))
      code.append(
        el(
          "span",
          line.startsWith("+") ? "add" : line.startsWith("-") ? "del" : "",
          line || " ",
        ),
      );
  } else if (title === "Usage example") {
    const tokens = raw.split(
      /('[^'\n]*'|"[^"\n]*"|@[.\w]+|\b(?:def|True|False|None|return|pass)\b)/g,
    );
    tokens.forEach((part, i) =>
      code.append(
        i % 2
          ? el(
              "b",
              part.startsWith("@")
                ? "decorator"
                : /^['"]/.test(part)
                  ? "literal"
                  : "keyword",
              part,
            )
          : part,
      ),
    );
  } else code.textContent = raw;
  parent.append(
    el("div", "row spacer", el("h3", "", title), copy),
    el("div", "snippet", code),
  );
}
function render(next) {
  tab = next;
  for (const b of tabs) {
    b.setAttribute("aria-selected", String(b.id === tab));
    b.setAttribute("aria-controls", "detail");
    b.tabIndex = b.id === tab ? 0 : -1;
  }
  const view = $("detail"),
    item = data(),
    live = resultKey(current);
  view.setAttribute("aria-labelledby", tab);
  view.replaceChildren();
  $("live").hidden = !active();
  if (active()) {
    const out = active().data;
    const link = el("a", "button", icon("download"), "Download ZIP");
    link.href = "/api/download/" + encodeURIComponent(out.download_id);
    link.download = "";
    const toggle = button(
      live ? "View archive" : "View live run",
      () => {
        active().show = !live;
        render(tab);
      },
      "",
    );
    $("live").replaceChildren(
      el(
        "b",
        "",
        live ? "Local pytest · " + out.elapsed_sec + "s" : "Archived results",
      ),
      ...(current.composed ? [] : [toggle]),
      ...(live ? [link] : []),
    );
  }
  const nop = live ? item.nop_score : item.nop,
    oracle = live ? item.oracle_score : item.oracle;
  const features = Object.keys(nop.feature_outcomes),
    regressions = Object.keys(nop.regression_outcomes);
  $("total").textContent = features.length + regressions.length;
  if (tab === "overview") {
    const scores = el(
      "div",
      "scores",
      el(
        "div",
        "score",
        ...["Agent", "Features", "Regressions", "Reward"].map((x) =>
          el("span", "", x),
        ),
      ),
      scoreRow("Nop", nop),
      scoreRow("Oracle", oracle),
    );
    scores.setAttribute("role", "table");
    scores.setAttribute("aria-label", "Test outcomes");
    [...scores.children].forEach((row, i) => {
      row.setAttribute("role", "row");
      [...row.children].forEach((cell) =>
        cell.setAttribute("role", i ? "cell" : "columnheader"),
      );
    });
    view.append(
      el(
        "div",
        "row",
        el("h3", "", live ? "Local results" : "Harbor results"),
        el("span", "badge", live ? "Live run" : "Archived trials"),
      ),
      scores,
      el(
        "p",
        "caption",
        "Nop tests the untouched code. Oracle applies the reference patch first.",
      ),
    );
    const example = item.instruction_md.match(/```python\n([\s\S]*?)\n```/);
    if (example) snippet(view, "Usage example", example[1]);
    view.append(
      el("h3", "spacer", "Edge cases"),
      el("p", "", item.edge_case.replaceAll("`", "")),
    );
    if (live) {
      const evidence = el(
        "details",
        "",
        el("summary", "", "Generation evidence"),
        el("p", "", item.novelty),
        el("code", "", "Upstream " + item.upstream_head),
      );
      for (const [key, nodes] of Object.entries(item.requirement_to_tests)) {
        evidence.append(
          el(
            "div",
            "record",
            el("b", "", key),
            el("small", "", nodes.join(" · ")),
          ),
        );
      }
      view.append(evidence);
    }
    if (live)
      view.append(
        el("h3", "spacer", "Package SHA-256"),
        el("code", "", item.content_sha256),
      );
  } else if (tab === "instruction")
    snippet(view, "instruction.md", item.instruction_md);
  else if (tab === "patch")
    snippet(view, "feature.patch", item.feature_patch, true);
  else {
    for (const [title, ids, key] of [
      ["Features", features, "feature_outcomes"],
      ["Regressions", regressions, "regression_outcomes"],
    ]) {
      view.append(el("h3", "spacer", title));
      for (const id of ids)
        view.append(
          el(
            "div",
            "record",
            el("code", "", id),
            el(
              "small",
              "",
              "Nop " + nop[key][id] + " · Oracle " + oracle[key][id],
            ),
          ),
        );
    }
    if (live)
      snippet(
        view,
        "Pytest outcomes",
        item.nop_stdout_tail + "\n\n" + item.oracle_stdout_tail,
      );
    else
      view.append(
        el(
          "p",
          "caption",
          "Nop trial " + nop.trial_id + " · Oracle trial " + oracle.trial_id,
        ),
      );
  }
}
tabs.forEach((b, i) => {
  b.onclick = () => render(b.id);
  b.onkeydown = (e) => {
    const target = {
      ArrowLeft: (i + 3) % 4,
      ArrowRight: (i + 1) % 4,
      Home: 0,
      End: 3,
    }[e.key];
    if (target === undefined) return;
    e.preventDefault();
    tabs[target].focus();
    tabs[target].click();
  };
});
async function request(path, method = "GET", body) {
  const resp = await fetch(path, {
    method,
    ...(body
      ? {
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }
      : {}),
  });
  if (!resp.ok) {
    const err = await resp.json().catch(() => ({}));
    throw Error(
      typeof err.detail === "string"
        ? err.detail
        : "Request failed (" + resp.status + "). Try again.",
    );
  }
  return resp;
}
function progress(text) {
  $("progress").textContent = text;
  $("progress").hidden = false;
}
function failure(err) {
  $("alert").textContent = err.message;
  $("alert").hidden = false;
  $("alert").scrollIntoView({ block: "nearest" });
}
async function run(message, action) {
  if (busy) return;
  busy = true;
  controls();
  $("alert").hidden = true;
  progress(message);
  try {
    await action();
  } catch (err) {
    failure(err);
  } finally {
    busy = false;
    controls();
    $("progress").hidden = true;
  }
}
$("generate").onclick = () => generate(current);
function generate(target) {
  return run("Preparing " + target.task_id + "…", async () => {
    const response = await request(
      "/api/generate/stream?task_id=" + encodeURIComponent(target.task_id),
    );
    let buffer = "";
    for await (const chunk of response.body.pipeThrough(
      new TextDecoderStream(),
    )) {
      buffer += chunk;
      const frames = buffer.split("\n\n");
      buffer = frames.pop();
      for (const frame of frames) {
        const [event, line] = frame.split("\n");
        const payload = JSON.parse(line.slice(6));
        if (event === "event: error") throw Error(payload.message);
        if (event === "event: stage") progress(payload.message);
        if (event === "event: result") {
          if (payload.task_id !== target.task_id)
            throw Error("Wrong task returned.");
          results.set(target.task_id, { data: payload, show: true });
          if (target.transform) addCustom(target, payload);
          else render("overview");
          return;
        }
      }
    }
    throw Error("The run ended before results arrived. Please retry.");
  });
}
$("verify").onclick = () =>
  run("Checking packages and recorded trials…", async () => {
    const info = await (await request("/api/verify-batch", "POST")).json();
    showDialog(
      "Batch verified",
      el(
        "span",
        "badge good",
        info.verified_packages +
          " packages · " +
          info.verified_trials +
          " archived trials",
      ),
      ...info.packages.map((t) =>
        el(
          "div",
          "record",
          el("b", "", family(t)[3]),
          el(
            "small",
            "",
            "Nop " +
              t.nop.reward +
              " · Oracle " +
              t.oracle.reward +
              " · SHA-256",
          ),
          el("code", "", t.content_sha256),
        ),
      ),
    );
  });
$("mutate").onclick = () =>
  run(
    "Testing a deliberate change against the reference solution…",
    async () => {
      const info = await (
        await request("/api/mutation-demo", "POST", {
          task_id: current.task_id,
        })
      ).json();
      const score = info.score;
      showDialog(
        "Mutation caught",
        el(
          "span",
          "badge good",
          score.feature_failed +
            " of " +
            score.feature_total +
            " feature tests failed · Reward " +
            score.reward,
        ),
        el("p", "", info.mutation_description),
        el(
          "p",
          "",
          score.regression_passed +
            " regressions passed in " +
            info.elapsed_sec +
            "s.",
        ),
      );
      snippet($("body"), "Mutation diff", info.mutation_diff, true);
      snippet($("body"), "Pytest outcomes", info.pytest_stdout_tail);
    },
  );
$("inspect").onclick = () =>
  run("Indexing Click symbols and checking upstream keywords…", async () => {
    const r = await (await request("/api/inspect-repo", "POST")).json();
    showDialog(
      "Repository inspection",
      el(
        "p",
        "",
        "Click " +
          r.project_version +
          " · " +
          (r.clean_status ? "Clean" : "Modified") +
          " · " +
          r.license_id +
          " · Python " +
          r.requires_python,
      ),
      el("code", "", "Base " + r.base_commit),
      el("p", "", "Upstream " + (r.upstream_head || "unavailable")),
      el(
        "h3",
        "",
        r.symbol_count +
          " symbols · " +
          r.regression_count +
          " regression candidates",
      ),
      ...r.families.map((f) =>
        el(
          "div",
          "record",
          el("b", "", family(f)[3]),
          el(
            "small",
            "",
            f.target_files.join(", ") +
              " · " +
              (f.is_target_novel
                ? "No target keyword hits"
                : r.upstream_head
                  ? "Keyword match"
                  : "Upstream unchecked"),
          ),
          el("code", "", f.keywords.join(", ")),
        ),
      ),
      el(
        "details",
        "",
        el("summary", "", "Sample symbols and test IDs"),
        el(
          "pre",
          "",
          r.sample_symbols
            .map((s) => s.key + " · " + s.start_line + "–" + s.end_line)
            .concat(r.sample_regressions)
            .join("\n"),
        ),
      ),
    );
  });
async function init() {
  controls();
  try {
    const [repo, portfolio, catalogue] = await Promise.all(
      ["/health", "/api/portfolio", "/api/recipes"].map(async (url) =>
        (await request(url)).json(),
      ),
    );
    recipes = catalogue;
    tasks = portfolio.tasks;
    ready = repo.click_repo_ready;
    $("health").textContent = ready ? "Connected" : "Offline";
    $("health").classList.toggle("good", ready);
    $("sha").textContent = repo.base_commit.slice(0, 8);
    $("sha").title = repo.base_commit;
    $("count").textContent = tasks.length;
    $("choices").replaceChildren(
      ...tasks.map((t) => {
        const [label, api, symbol] = family(t);
        const b = button("", () => select(t), "choice");
        b.append(
          el("span", "tile", icon(symbol)),
          el("span", "", label, el("small", "", api)),
          icon("arrow"),
        );
        return b;
      }),
    );
    select(tasks[0]);
    document.querySelector("article").hidden = false;
    if (!ready)
      failure(
        Error("Archive mode. " + repo.setup_issue + " Restart after setup."),
      );
  } catch (err) {
    $("choices").textContent = "Reload to try again.";
    failure(err);
  }
  controls();
}
init();
