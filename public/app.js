const h = React.createElement;
const { useState, useEffect, useRef } = React;
const examples =
  "The city council published its annual transport report on Tuesday. The report lists changes to bus routes and compares passenger numbers with figures from the previous year.";
const paths = {
  news: "M4 4h16v16H4z M7 8h4v4H7z M14 8h3 M14 11h3 M7 15h10 M7 18h7",
  image: "M3 4h18v16H3z M4 17l5-6 4 4 3-3 5 6 M16 8h.1",
  history: "M3 11a9 9 0 1 1 2 7 M3 5v6h6 M12 7v5l4 2",
  scan: "M3 8V3h5 M16 3h5v5 M21 16v5h-5 M8 21H3v-5 M6 12h12",
  lock: "M6 10h12v10H6z M9 10V7a3 3 0 0 1 6 0v3",
  layers: "M12 3l9 5-9 5-9-5z M3 12l9 5 9-5 M3 16l9 5 9-5",
  upload: "M12 16V3 M7 8l5-5 5 5 M4 15v6h16v-6",
};
function icon(name, size = 19) {
  return h(
    "svg",
    {
      width: size,
      height: size,
      viewBox: "0 0 24 24",
      fill: "none",
      stroke: "currentColor",
      strokeWidth: 1.6,
      strokeLinecap: "round",
      strokeLinejoin: "round",
      "aria-hidden": true,
    },
    h("path", { d: paths[name] }),
  );
}
function Lens() {
  const ref = useRef(null);
  useEffect(() => {
    const canvas = ref.current,
      c = canvas.getContext("2d");
    c.scale(2, 2);
    const x = 223,
      y = 124;
    c.strokeStyle = "#335340";
    c.lineWidth = 0.55;
    for (let i = 0; i < 18; i++) {
      c.beginPath();
      c.moveTo(i * 24, 0);
      c.lineTo(i * 24, 250);
      c.stroke();
    }
    for (let i = 0; i < 11; i++) {
      c.beginPath();
      c.moveTo(0, i * 24);
      c.lineTo(420, i * 24);
      c.stroke();
    }
    const glow = c.createRadialGradient(x, y, 15, x, y, 132);
    glow.addColorStop(0, "#172d22");
    glow.addColorStop(0.65, "#203c2a");
    glow.addColorStop(1, "#11221900");
    c.fillStyle = glow;
    c.fillRect(0, 0, 420, 250);
    for (let i = 0; i < 180; i++) {
      let a = (i * Math.PI) / 90;
      c.beginPath();
      for (let j = 0; j <= 65; j++) {
        const t = j / 65,
          r =
            36 + 62 * t + 3 * Math.sin(a * 13 + t * 5) * Math.sin(Math.PI * t),
          b =
            a +
            0.95 * t +
            0.095 * Math.sin(a * 9 + t * 6) * Math.sin(Math.PI * t);
        const px = x + r * Math.cos(b),
          py = y + r * Math.sin(b);
        if (j) c.lineTo(px, py);
        else c.moveTo(px, py);
      }
      c.strokeStyle =
        "hsla(" +
        (94 + (i % 28)) +
        ",79%," +
        (47 + 19 * Math.sin(a * 7)) +
        "%,.85)";
      c.lineWidth = 0.85;
      c.stroke();
    }
    for (const r of [33, 102, 111]) {
      c.beginPath();
      c.arc(x, y, r, 0, 2 * Math.PI);
      c.strokeStyle = "#86aa70";
      c.lineWidth = 0.55;
      c.stroke();
    }
    c.strokeStyle = "#a6f78e";
    c.beginPath();
    c.moveTo(x - 7, y);
    c.lineTo(x + 7, y);
    c.moveTo(x, y - 7);
    c.lineTo(x, y + 7);
    c.stroke();
  }, []);
  return h("canvas", {
    ref,
    width: 840,
    height: 500,
    className: "lens",
    "aria-hidden": true,
  });
}
async function api(path, options) {
  const r = await fetch(path, options);
  if (!r.ok) {
    if (r.status === 401 && !path.startsWith("/api/auth/")) window.dispatchEvent(new Event("session-expired"));
    let e = await r.json().catch(() => ({}));
    throw Error(
      typeof e.detail === "string"
        ? e.detail
        : "Request failed. Please try again.",
    );
  }
  return r.json();
}
function App({username, signOut}) {
  const [page, go] = useState("studio"),
    [mode, modeSet] = useState("news"),
    [entry, setEntry] = useState("text"),
    [txt, setTxt] = useState(""),
    [url, setUrl] = useState(""),
    [file, setFile] = useState(null),
    [preview, setPreview] = useState(""),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [report, setReport] = useState(null),
    [history, setHistory] = useState([]),
    [historyError, setHistoryError] = useState(""),
    [filter, setFilter] = useState("all"),
    [query, setQuery] = useState(""),
    [admin,setAdmin]=useState(false), [imageLimit,setImageLimit]=useState(8),
    [loaded, setLoaded] = useState(false);
  const resultRef = useRef(null);
  useEffect(() => {
    if (report && page === "studio") resultRef.current?.focus({preventScroll:false});
  }, [report]);
  async function refresh() {
    try {
      setHistory(await api("/api/history"));
      setHistoryError("");
    } catch (e) {
      setHistoryError(e.message);
    } finally {
      setLoaded(true);
    }
  }
  useEffect(() => {
    refresh();
    api("/api/storage").then(s => {setAdmin(s.admin);setImageLimit(s.imageLimitMb || 8)}).catch(() => {});
  }, []);
  useEffect(() => {
    if (!file) {
      setPreview("");
      return;
    }
    const src = URL.createObjectURL(file);
    setPreview(src);
    return () => URL.revokeObjectURL(src);
  }, [file]);
  function moduleSelect(m) {
    modeSet(m);
    setReport(null);
    setError("");
  }
  function chooseFile(f) {
    if (!f) return;
    if (
      f.size > imageLimit * 1024 * 1024 ||
      !["image/png", "image/jpeg", "image/webp"].includes(f.type)
    ) {
      setError("Choose a JPG, PNG or WebP up to "+imageLimit+" MB.");
      setReport(null);
      setFile(null);
      return;
    }
    setFile(f);
    setReport(null);
    setError("");
  }
  async function submit(e) {
    e.preventDefault();
    setError("");
    setReport(null);
    setBusy(true);
    try {
      let result;
      if (mode === "image") {
        if (!file) throw Error("Choose an image first.");
        result = await api("/api/image", {
          method: "POST",
          headers: {
            "X-Filename": encodeURIComponent(file.name),
            "Content-Type": file.type,
          },
          body: file,
        });
      } else {
        result = await api("/api/news", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(entry === "text" ? { text: txt } : { url }),
        });
      }
      setReport(result);
      await refresh();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  const button = (label, props = {}) =>
    h("button", { type: "button", ...props }, label);
  function reportPanel(r) {
    return h(
      "section",
      { className: "panel result", "aria-live": "polite" },
      h("span", { className: "eyebrow" }, "ASSESSMENT"),
      h("h2", null, r.verdict),
      h("p", null, r.title),
      h(
        "div",
        { className: "metrics" },
        h(
          "div",
          null,
          h("strong", null, r.confidence + "%"),
          "Model confidence",
        ),
        h(
          "div",
          null,
          h("strong", null, r.risk + "%"),
          r.kind === "news" ? "Fake-news class score" : "Deepfake class score",
        ),
      ),
      h("div", {className:"riskTrack", "aria-hidden":true}, h("i", {style:{width:r.risk+"%"}})),
      h("h3", null, "Reading this result"),
      h(
        "ul",
        null,
        r.details.map((d, i) => h("li", { key: i }, d)),
      ),
    );
  }
  const nav = (key, label) =>
    button(label, {
      className: page === key ? "nav active" : "nav",
      onClick: () => {
        go(key);
        if (key === "history") refresh();
      },
    });
  const mod = (key, label, desc) =>
    button(
      h(
        React.Fragment,
        null,
        icon(key, 23),
        h("span", null, h("b", null, label), h("small", null, desc)),
        h("i", null),
      ),
      {
        className: "module " + (mode === key ? "selected" : ""),
        disabled: busy,
        "aria-pressed": mode === key,
        onClick: () => moduleSelect(key),
      },
    );
  const side = (key, title, detail) =>
    h(
      "div",
      { className: "step" },
      icon(key),
      h("div", null, h("b", null, title), h("p", null, detail)),
    );
  const list = history.filter(r => (filter === "all" || r.kind === filter) &&
    (r.title + " " + r.verdict).toLowerCase().includes(query.trim().toLowerCase()));
  function showSaved(r) {
    modeSet(r.kind); setError(""); go("studio"); setReport(r);
    requestAnimationFrame(() => resultRef.current?.focus());
  }
  return h(
    React.Fragment,
    null,
    h(
      "header",
      null,
      h(
        "div",
        { className: "headinner" },
        h(
          "a",
          {
            href: "#",
            className: "brand",
            onClick: (e) => {
              e.preventDefault();
              go("studio");
            },
          },
          h("span", { className: "brandicon" }, icon("scan", 24)),
          "TruthLens",
        ),
        h(
          "nav",
          { "aria-label": "Workspace navigation" },
          nav("studio", "Studio"),
          nav("history", "History"),admin && nav("admin","Admin"),
        ),
        h("div", {className:"accountMenu"},h("span",{className:"avatar","aria-hidden":true},username[0].toUpperCase()),h("span",{className:"accountName"},username),button("Sign out",{className:"signout",onClick:signOut,disabled:busy})),
      ),
    ),
    h(
      "main",
      null,
      h(
        "section",
        { className: "hero" },
        h(
          "div",
          { className: "heroText" },
          h(
            "span",
            { className: "eyebrow heroLabel" },
            h("i"),
            "CONTENT VERIFICATION",
          ),
          h(
            "h1",
            null,
            page === "studio" ? "Verification studio" : page==="admin" ? "Administration" : "Analysis history",
          ),
          h(
            "p",
            null,
            page === "studio"
              ? "Examine news and images for signs of manipulation."
              : page==="admin" ? "Review accounts and analysis activity." : "Revisit the assessments saved in this workspace.",
          ),
        ),
        h(Lens),
      ),
      page==="admin" && admin ? h(AdminPanel) : page === "studio"
        ? h(
            "div",
            { className: "columns" },
            h(
              "div",
              null,
              h(
                "form",
                { className: "panel", onSubmit: submit },
                h("div", {className:"formhead"}, h("h2", null, "New analysis"), h("span", {className:"modelLabel"}, mode === "news" ? "RoBERTa" : "Vision Transformer")),
                h(
                  "div",
                  { className: "modules" },
                  mod("news", "News analysis", "Text or article URL"),
                  mod("image", "Image analysis", "Deepfake detection"),
                ),
                h(
                  "fieldset",
                  { disabled: busy },
                  mode === "news"
                    ? h(
                        React.Fragment,
                        null,
                        h(
                          "div",
                          { className: "switch" },
                          ...["text", "url"].map((k) =>
                            button(
                              k === "text" ? "Paste text" : "Article URL",
                              {
                                key: k,
                                className: k === entry ? "on" : "",
                                "aria-pressed": k === entry,
                                onClick: () => {
                                  setEntry(k);
                                  setError("");
                                  setReport(null);
                                },
                              },
                            ),
                          ),
                        ),
                        entry === "text"
                          ? h(
                              React.Fragment,
                              null,
                              h(
                                "div",
                                { className: "labelrow" },
                                h(
                                  "label",
                                  { htmlFor: "article" },
                                  "Article text",
                                ),
                                button("Use sample", {
                                  className: "sample",
                                  onClick: () => {
                                    setTxt(examples);
                                    setReport(null);
                                    setError("");
                                  },
                                }),
                              ),
                              h("textarea", {
                                id: "article",
                                required: true,
                                maxLength: 50000,
                                placeholder:
                                  "Paste an English headline and article body here…",
                                value: txt,
                                onChange: (e) => {
                                  setTxt(e.target.value);
                                  setReport(null);
                                },
                              }),
                              h(
                                "small",
                                { className: "hint" },
                                "Minimum 12 words",
                                h(
                                  "span",
                                  null,
                                  txt.length.toLocaleString() + " / 50,000",
                                ),
                              ),
                            )
                          : h(
                              React.Fragment,
                              null,
                              h("label", { htmlFor: "url" }, "Article URL"),
                              h("input", {
                                id: "url",
                                type: "url",
                                required: true,
                                placeholder: "https://example.com/article",
                                value: url,
                                onChange: (e) => {
                                  setUrl(e.target.value);
                                  setReport(null);
                                },
                              }),
                              h(
                                "small",
                                { className: "hint" },
                                "Use a publicly accessible English article.",
                              ),
                            ),
                      )
                    : h(
                        "label",
                        {
                          className: "drop",
                          onDragOver: (e) => e.preventDefault(),
                          onDrop: (e) => {
                            e.preventDefault();
                            if (!busy) chooseFile(e.dataTransfer.files[0]);
                          },
                        },
                        preview
                          ? h("img", {
                              src: preview,
                              alt: "Selected image preview",
                            })
                          : icon("upload", 30),
                        h(
                          "b",
                          null,
                          file ? file.name : "Choose or drop an image",
                        ),
                        h("small", null, "JPG, PNG or WebP · Up to "+imageLimit+" MB"),
                        h("input", {
                          type: "file",
                          accept: "image/jpeg,image/png,image/webp",
                          onChange: (e) => chooseFile(e.target.files[0]),
                        }),
                      ),
                ),
                error && h("p", { role: "alert", className: "error" }, error),
                h(
                  "div",
                  { className: "actions" },
                  h(
                    "button",
                    { className: "primary", disabled: busy },
                    icon("scan"),
                    busy ? "Analyzing…" : "Run analysis",
                  ),
                ),
              ),
              report && h("div", {ref:resultRef, tabIndex:-1, className:"reportFocus"}, reportPanel(report)),
            ),
            h(
              "aside",
              { className: "sidebar" },
              h("section", {className:"panel recent"},
                h("div",{className:"formhead"}, h("h2",null,"Recent activity"), button("View all",{className:"sample",onClick:()=>{go("history");refresh()}})),
                historyError ? h("p",{role:"alert"},historyError) :
                history.length ? history.slice(0,3).map(r=>button(h(React.Fragment,null,icon(r.kind),
                  h("span",null,h("b",null,r.title),h("small",null,r.verdict+" · "+new Date(r.created).toLocaleDateString()))),
                  {key:r.id,className:"recentRow",onClick:()=>showSaved(r)})) :
                h("div",{className:"emptyActivity"},icon("history",28),h("b",null,loaded?"Your first assessment starts here":"Loading activity…"),
                  h("small",null,"Completed analyses appear here for quick review."))),
              h("section",{className:"panel guide"}, h("span",{className:"eyebrow"},"MODEL NOTES"),
                h("h2",null, mode==="news"?"Reading a news score":"Reading an image score"),
                side("layers",mode==="news"?"Language patterns":"Visual patterns",mode==="news"?"RoBERTa examines up to 512 tokens from the headline and article.":"The vision transformer analyzes a 224 × 224 view of the image."),
                side("scan","Confidence", "When neither class reaches 70%, the assessment is marked uncertain."),
                h("div",{className:"note"},mode==="news"?"Compare the claim with independent reporting before drawing a conclusion.":"Review the original image and its source alongside the model score."))
            ),
          )
        : h(
            "section",
            { className: "panel history" },
            h(
              "div",
              { className: "labelrow" },
              h("h2", null, "Saved assessments"),
              h(
                "select",
                {
                  "aria-label": "Filter by module",
                  value: filter,
                  onChange: (e) => setFilter(e.target.value),
                },
                h("option", { value: "all" }, "All modules"),
                h("option", { value: "news" }, "News"),
                h("option", { value: "image" }, "Images"),
              ),
            ),
            h("input",{type:"search",className:"historySearch","aria-label":"Search saved assessments",placeholder:"Search by title or verdict…",value:query,onChange:e=>setQuery(e.target.value)}),
            historyError && h("p", { role: "alert" }, historyError),
            list.length
              ? list.map((r) =>
                  h(
                    "details",
                    { key: r.id },
                    h(
                      "summary",
                      null,
                      icon(r.kind),
                      h(
                        "div",
                        null,
                        h("b", null, r.title),
                        h("small", null, new Date(r.created).toLocaleString()),
                      ),
                      h("span", null, r.verdict),
                    ),
                    reportPanel(r),
                  ),
                )
              : !historyError && h("p", {className:"empty"}, loaded ? "No assessments match this view." : "Loading assessments…"),
          ),
    ),
    h(
      "footer",
      null,
      h("strong", null, "TruthLens"),
      h("span", null, "Content verification workspace"),
    ),
  );
}
function Access({onSuccess}) {
  const [register, setRegister] = useState(false), [visible, setVisible] = useState(false);
  const [busy, setBusy] = useState(false), [error, setError] = useState("");
  async function submit(event) {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(event.currentTarget));
    setBusy(true); setError("");
    try {
      const account = await api("/api/auth/" + (register ? "register" : "login"), {
        method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(values)
      });
      onSuccess(account.username);
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }
  return h("main",{className:"access"},
    h("section",{className:"accessArt"},
      h("div",{className:"brand"},h("span",{className:"brandicon"},icon("scan",24)),"TruthLens"),
      h("div",{className:"instrument"}, h(Lens)),
      h("div",{className:"accessCaption"},h("span",{className:"eyebrow"},"VERIFICATION STUDIO"),
        h("h1",null,"A closer look."),
        h("p",null,"Examine news and images, explore model scores and keep your assessments together."))),
    h("section",{className:"accessPanel"},
      h("form",{key:String(register), onSubmit:submit,className:"accessForm"},
        h("div",{className:"accessTabs"}, ...["Sign in","Create account"].map((label,i)=>
          h("button",{key:label,type:"button",className:register===Boolean(i)?"on":"",disabled:busy,"aria-pressed":register===Boolean(i),onClick:()=>{setRegister(Boolean(i));setError("");setVisible(false)}},label))),
        h("h2",null,register?"Create your account":"Welcome back"),
        h("p",null,register?"Choose a username for your local workspace.":"Sign in to your TruthLens workspace."),
        h("label",{htmlFor:"username"},"Username"),
        h("input",{id:"username",name:"username",autoComplete:"username",required:true,minLength:3,maxLength:32,pattern:register?"[A-Za-z0-9_.\\-]{3,32}":undefined,placeholder:"Your username"}),
        h("label",{htmlFor:"password"},"Password"),
        h("div",{className:"passwordWrap"}, h("input",{id:"password",name:"password",type:visible?"text":"password",required:true,minLength:register?10:1,maxLength:128,autoComplete:register?"new-password":"current-password",placeholder:register?"At least 10 characters":"Enter your password"}),
          h("button",{type:"button","aria-label":visible?"Hide password":"Show password",onClick:()=>setVisible(!visible)},visible?"Hide":"Show")),
        register && h("small",{className:"authHint"},"Use 3–32 letters, numbers, dots, dashes or underscores for your username."),
        error && h("p",{className:"error",role:"alert"},error),
        h("button",{className:"primary authSubmit",disabled:busy},busy?"Please wait…":register?"Create account and enter":"Sign in"),
        h("div",{className:"authFoot"},icon("lock",15),"Your analysis history is private to your account."))));
}

function AdminPanel() {
  const [rows, setRows]=useState(null), [error,setError]=useState(""),[search,setSearch]=useState("");
  async function load(){try{const result=await api("/api/admin/overview");setRows(result.accounts);setError("")}catch(e){setError(e.message);setRows(null)}}
  useEffect(()=>{load()},[]);
  return h("section",{className:"panel"},h("div",{className:"formhead"},h("h2",null,"Account activity"),h("button",{className:"sample",onClick:load},"Refresh")),
    error ? h("p",{role:"alert"},error) : rows===null ? h("p",null,"Loading accounts…") : h(React.Fragment,null,
    h("p",null,rows.length+" accounts · "+rows.reduce((sum,row)=>sum+row.reports,0)+" saved account assessments"),
    h("input",{type:"search",className:"historySearch",value:search,"aria-label":"Find an account",placeholder:"Find an account…",onChange:e=>setSearch(e.target.value)}),
    h("div",{style:{overflowX:"auto"}},h("table",{className:"adminTable"},h("thead",null,h("tr",null,...["Username","Role","Analyses","Last analysis"].map(s=>h("th",{key:s},s)))),
    h("tbody",null,rows.filter(r=>r.username.includes(search.toLowerCase())).map(r=>h("tr",{key:r.username},h("td",null,r.username),h("td",null,r.admin?"Administrator":"Member"),h("td",null,r.reports),h("td",null,r.lastAnalysis?new Date(r.lastAnalysis).toLocaleString():"No analyses"))))))));
}
function Workspace() {
  const [username,setUser] = useState(undefined), [error,setError] = useState("");
  async function restore(){
    try { const session=await api("/api/session"); setUser(session.username); setError(""); }
    catch(err){setError(err instanceof TypeError ? "Unable to connect to TruthLens. Check your connection and retry." : err.message);}
  }
  useEffect(()=>{restore(); const expired=()=>setUser(null); window.addEventListener("session-expired",expired);return()=>window.removeEventListener("session-expired",expired)},[]);
  async function logout(){
    try { await api("/api/auth/logout",{method:"POST"});setUser(null);setError(""); }
    catch(err){setError("Sign-out failed. Please try again.");}
  }
  return h(React.Fragment,null,error && h("div",{role:"alert",className:"connectionError"},error," ",h("button",{onClick:restore},"Retry connection")),
    username===undefined ? (error ? null : h("main",null,"Opening workspace…")) :
    username ? h(App,{username,signOut:logout}) : h(Access,{onSuccess:setUser}));
}
ReactDOM.createRoot(document.getElementById("root")).render(h(Workspace));
