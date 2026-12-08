// NearMiss deck. Run: NODE_PATH=../../deliverables/deckbuild/node_modules node build_deck.js
const pptxgen = require("pptxgenjs");
const React = require("react");
const ReactDOMServer = require("react-dom/server");
const sharp = require("sharp");
const fa = require("react-icons/fa");

const INK = "111827", TEXT = "374151", MUTED = "6B7280", FAINT = "9CA3AF", LINE = "E5E7EB";
const CARD = "FAF9F8", BLUE = "7F1D2D", BLUE_T = "FBF3F4", BLUE_D = "5C1420", RED = "7F1D2D", RED_T = "FBF3F4", GREEN = "15803D";
const SOFTLINE = "EBCDD2", ARROW = "D6A3AC", FLOW = "94A3B8";
// Colour rule: burgundy = NearMiss, the agents and danger. Gold (from the app icon) = people. Everything else black and grey.
const BRAND = { c: "7F1D2D", t: "FBF3F4", r: "EBCDD2" };
const GOLD = { c: "A16207", t: "FEF8EA", r: "EFD9A3" };
const PLAIN = { c: INK, t: CARD, r: LINE };
const AGENT = { Worker: GOLD, Manager: GOLD };
const FONT = "Aptos";
const W = 13.333;

const MARK = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">
<defs><clipPath id="c"><rect width="24" height="24" rx="5"/></clipPath></defs>
<g clip-path="url(#c)"><rect width="24" height="24" fill="#ffc72c"/><path d="M-2 14 10 2h5L3 14zm7 8L21 10v5l-7 7z" fill="#111"/></g></svg>`;

const BG = `<svg xmlns="http://www.w3.org/2000/svg" width="1920" height="1080" viewBox="0 0 1920 1080">
<defs><linearGradient id="b" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#140103"/><stop offset="0.6" stop-color="#36040C"/><stop offset="1" stop-color="#560716"/></linearGradient>
<radialGradient id="v" cx="0.78" cy="0.62" r="0.75"><stop offset="0" stop-color="#8E0F24" stop-opacity="0.38"/><stop offset="1" stop-color="#000000" stop-opacity="0.2"/></radialGradient></defs>
<rect width="1920" height="1080" fill="url(#b)"/><rect width="1920" height="1080" fill="url(#v)"/></svg>`;

async function png(svg, w, h) {
  const buf = await sharp(Buffer.from(svg)).resize(w, h).png().toBuffer();
  return "image/png;base64," + buf.toString("base64");
}
async function icon(Comp, color, size = 160) {
  return png(ReactDOMServer.renderToStaticMarkup(React.createElement(Comp, { color: "#" + color, size: String(size) })), size, size);
}

function T(s, text, o) {
  s.addText(text, { fontFace: FONT, color: TEXT, isTextBox: true, margin: 0, valign: "top", ...o });
}
function header(s, kicker, title, sub) {
  T(s, kicker.toUpperCase(), { x: 0.75, y: 0.55, w: 11.8, h: 0.3, fontSize: 12, bold: true, color: BLUE, charSpacing: 2 });
  T(s, title, { x: 0.75, y: 0.88, w: 11.8, h: 0.75, fontSize: 30, bold: true, color: INK });
  if (sub) T(s, sub, { x: 0.75, y: 1.62, w: 11.8, h: 0.45, fontSize: 16, color: MUTED });
}
function footer(s, n) {
  T(s, "NearMiss", { x: 0.75, y: 7.0, w: 3, h: 0.25, fontSize: 10, color: FAINT });
  T(s, String(n), { x: W - 1.25, y: 7.0, w: 0.5, h: 0.25, fontSize: 10, color: FAINT, align: "right" });
}
function card(pres, s, x, y, w, h, fill = CARD, line = LINE) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.12, fill: { color: fill }, line: { color: line, width: 1 } });
}
function arrow(pres, s, x1, y1, x2, y2, color = FAINT, dash) {
  s.addShape(pres.shapes.LINE, { x: Math.min(x1, x2), y: Math.min(y1, y2), w: Math.abs(x2 - x1) || 0.001, h: Math.abs(y2 - y1) || 0.001,
    flipH: x2 < x1, flipV: y2 < y1, line: { color, width: 1.5, endArrowType: "triangle", dashType: dash || "solid" } });
}

async function build() {
  const pres = new pptxgen();
  pres.layout = "LAYOUT_WIDE";
  pres.title = "NearMiss: no safety warning goes unanswered";
  const mark = await png(MARK, 256, 256);

  // 1 · Title
  {
    const s = pres.addSlide();
    s.addImage({ data: await png(BG, 1920, 1080), x: 0, y: 0, w: W, h: 7.5 });
    s.addImage({ data: mark, x: 0.9, y: 1.6, w: 1.0, h: 1.0 });
    T(s, "NearMiss", { x: 2.15, y: 1.5, w: 7, h: 1.15, fontSize: 60, bold: true, color: "FFFFFF", valign: "middle" });
    T(s, "No safety warning goes unanswered.", { x: 0.9, y: 2.95, w: 9, h: 0.6, fontSize: 28, color: "F3D6DB" });
    T(s, "A worker reports a hazard from their phone. NearMiss links it to every earlier warning, scores it with fixed safety rules, and puts the decision in front of the safety manager.",
      { x: 0.9, y: 3.85, w: 7.6, h: 1.4, fontSize: 17, color: "F2E6E8", lineSpacingMultiple: 1.15 });
    T(s, [{ text: "By  ", options: { color: "D9A9B2" } }, { text: "Deb Kumar Ghosh", options: { bold: true, color: "FFFFFF" } }],
      { x: 0.9, y: 5.6, w: 8, h: 0.45, fontSize: 18 });
    T(s, "MICROSOFT AGENT-A-THON  ·  LEVEL 3 ARCHITECT  ·  BUILT ON MICROSOFT FOUNDRY", { x: 0.9, y: 6.55, w: 10, h: 0.3, fontSize: 11, color: "D9A9B2", charSpacing: 2 });
    s.addNotes("Hi, I'm Deb Kumar Ghosh, and this is NearMiss. It's a multi-agent system that makes sure no safety warning gets ignored, before it turns into a disaster. Let's start with a real case.");
  }

  // 2 · Problem
  {
    const s = pres.addSlide();
    s.background = { color: "FFFFFF" };
    header(s, "The problem", "The warning was given. Nobody acted.", "Before most disasters, someone reported the danger. The report got lost.");
    const pains = [
      [fa.FaRegFileAlt, "Reports get lost", "They arrive by phone, on paper and in chats, across different shifts.", BRAND],
      [fa.FaEyeSlash, "Nobody sees the pattern", "Each report is handled on its own, so a repeat warning looks new.", BRAND],
      [fa.FaUserSlash, "Nobody is in charge", "No one owns the report, and there is no deadline.", BRAND],
      [fa.FaCommentSlash, "Workers give up", "When nothing happens, people stop reporting.", BRAND],
    ];
    for (let i = 0; i < 4; i++) {
      const x = 0.75 + (i % 2) * 3.55, y = 2.45 + Math.floor(i / 2) * 1.95;
      card(pres, s, x, y, 3.35, 1.75);
      const col = pains[i][3];
      s.addShape(pres.shapes.OVAL, { x: x + 0.28, y: y + 0.25, w: 0.56, h: 0.56, fill: { color: col.t }, line: { color: col.r } });
      s.addImage({ data: await icon(pains[i][0], col.c), x: x + 0.41, y: y + 0.38, w: 0.3, h: 0.3 });
      T(s, pains[i][1], { x: x + 0.3, y: y + 0.92, w: 2.9, h: 0.35, fontSize: 16.5, bold: true, color: INK });
      T(s, pains[i][2], { x: x + 0.3, y: y + 1.25, w: 2.85, h: 0.5, fontSize: 12.5, color: MUTED });
    }
    T(s, "IT KEEPS HAPPENING", { x: 8.15, y: 2.45, w: 4.4, h: 0.3, fontSize: 11, bold: true, color: MUTED, charSpacing: 2 });
    const cases = [["Seoul, 2022", "11 calls to the police in 4 hours", "159 died"], ["Beirut, 2020", "Officials warned in writing 6 times", "218 died"],
                   ["Surfside, Florida, 2021", "Damage reported in 2018 and again in 2021", "98 died"], ["London, 2017", "Residents warned about fire for years", "72 died"]];
    cases.forEach(([name, fact, toll], i) => {
      const y = 2.9 + i * 0.85;
      s.addShape(pres.shapes.LINE, { x: 8.15, y: y - 0.08, w: 4.45, h: 0, line: { color: LINE, width: 1 } });
      T(s, name, { x: 8.15, y, w: 3.2, h: 0.3, fontSize: 14, bold: true, color: INK });
      T(s, fact, { x: 8.15, y: y + 0.32, w: 3.6, h: 0.3, fontSize: 12.5, color: MUTED });
      T(s, toll, { x: 11.3, y, w: 1.3, h: 0.3, fontSize: 14, bold: true, color: BRAND.c, align: "right" });
    });
    T(s, [{ text: "Every year, ", options: { color: MUTED } }, { text: "2.93 million people", options: { bold: true, color: INK } }, { text: " die because of their work  (ILO)", options: { color: MUTED } }],
      { x: 0.75, y: 6.45, w: 9, h: 0.35, fontSize: 15 });
    footer(s, 2);
    s.addNotes("And it's not just one case. Reports get lost, nobody sees the pattern, nobody is in charge, and in the end, workers just give up. It happened in Seoul, Beirut, Surfside and London.   ▶ next slide");
  }

  // 3 · Solution
  {
    const s = pres.addSlide();
    s.background = { color: "FFFFFF" };
    header(s, "The solution", "How NearMiss fixes it", "The worker reports in seconds. The safety manager decides with everything in front of them.");
    const steps = [
      [fa.FaMobileAlt, "Report", "Speak, type or send a photo, in any language.", GOLD],
      [fa.FaLink, "Connect", "NearMiss finds every earlier report about the same equipment.", BRAND],
      [fa.FaClipboardCheck, "Score", "Fixed safety rules decide how urgent it is. No guessing.", BRAND],
      [fa.FaBookOpen, "Compare", "It shows a real disaster that started the same way.", BRAND],
      [fa.FaUserCheck, "Decide", "The safety manager approves or closes it. The worker sees the result.", GOLD],
    ];
    for (let i = 0; i < 5; i++) {
      const x = 0.75 + i * 2.43;
      const col = steps[i][3];
      card(pres, s, x, 2.45, 2.2, 2.75, i === 4 ? col.t : CARD, i === 4 ? col.r : LINE);
      s.addShape(pres.shapes.OVAL, { x: x + 0.28, y: 2.75, w: 0.62, h: 0.62, fill: { color: i === 4 ? "FFFFFF" : col.t }, line: { color: col.r } });
      s.addImage({ data: await icon(steps[i][0], col.c), x: x + 0.43, y: 2.9, w: 0.32, h: 0.32 });
      T(s, `${i + 1}. ${steps[i][1]}`, { x: x + 0.28, y: 3.6, w: 1.85, h: 0.4, fontSize: 18, bold: true, color: INK });
      T(s, steps[i][2], { x: x + 0.28, y: 4.05, w: 1.75, h: 1.05, fontSize: 13, color: MUTED });
      if (i < 4) arrow(pres, s, x + 2.22, 3.82, x + 2.41, 3.82, FLOW);
    }
    const principles = [["AI understands the report", "It reads words, photos and languages, and writes the summary.", BRAND],
                        ["Code does the scoring", "The same report always gets the same score.", BRAND],
                        ["A person makes the call", "Nothing is stopped or closed without the safety manager.", GOLD]];
    principles.forEach(([h, d, col], i) => {
      const x = 0.75 + i * 4.0;
      s.addShape(pres.shapes.RECTANGLE, { x, y: 5.6, w: 0.06, h: 0.9, fill: { color: col.c }, line: { color: col.c } });
      T(s, h, { x: x + 0.25, y: 5.6, w: 3.5, h: 0.35, fontSize: 16, bold: true, color: INK });
      T(s, d, { x: x + 0.25, y: 5.98, w: 3.5, h: 0.55, fontSize: 13, color: MUTED });
    });
    footer(s, 3);
    s.addNotes("NearMiss fixes this. The worker reports by voice, photo or text. NearMiss connects it to earlier reports on the same equipment, scores it with fixed rules, and compares it with a real disaster. Then the safety manager decides.   ▶ next slide");
  }

  // 4 · Multi-agent workflow
  {
    const s = pres.addSlide();
    s.background = { color: "FFFFFF" };
    header(s, "Multi-agent workflow", "Six Foundry agents, one job each, two human decisions", "Connected as one code-based workflow with Microsoft Agent Framework.");
    const node = (x, y, w, label, sub, human) => {
      const col = AGENT[label.split(" ")[0]] || BRAND;
      card(pres, s, x, y, w, 0.82, human ? "FFFFFF" : col.t, human ? col.c : col.r);
      if (human) s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h: 0.82, rectRadius: 0.12, fill: { type: "none" }, line: { color: col.c, width: 1.5, dashType: "dash" } });
      T(s, label, { x: x + 0.15, y: y + 0.12, w: w - 0.3, h: 0.32, fontSize: 14, bold: true, color: human ? col.c : INK, align: "center" });
      T(s, sub, { x: x + 0.1, y: y + 0.45, w: w - 0.2, h: 0.3, fontSize: 10.5, color: MUTED, align: "center" });
    };
    const Y = 2.55;
    node(0.75, Y, 1.75, "Worker", "voice · photo · text", true);
    node(2.85, Y, 1.75, "Intake", "words + photo → facts");
    node(4.95, Y, 1.95, "Pattern + engine", "links · scores · verdict");
    node(7.25, Y, 1.75, "Precedent", "rules + real case");
    node(9.35, Y, 1.75, "Brief", "decision brief + memory");
    node(11.0 + 0.45, Y, 1.4, "Manager", "decides", true);
    arrow(pres, s, 2.52, Y + 0.41, 2.83, Y + 0.41, FLOW);
    arrow(pres, s, 4.62, Y + 0.41, 4.93, Y + 0.41, FLOW);
    arrow(pres, s, 6.92, Y + 0.41, 7.23, Y + 0.41, FLOW);
    arrow(pres, s, 9.02, Y + 0.41, 9.33, Y + 0.41, FLOW);
    arrow(pres, s, 11.12, Y + 0.41, 11.43, Y + 0.41, FLOW);
    node(11.45, Y + 1.15, 1.4, "Recorder", "records it");
    arrow(pres, s, 12.15, Y + 0.84, 12.15, Y + 1.13, FLOW);
    T(s, "If the equipment is unclear, Intake asks the worker one question", { x: 0.75, y: Y + 0.95, w: 4.2, h: 0.3, fontSize: 10.5, italic: true, color: MUTED });
    T(s, "WATCH and LOG skip Precedent and need no decision", { x: 4.95, y: Y + 0.95, w: 4.3, h: 0.3, fontSize: 10.5, italic: true, color: MUTED });
    T(s, "Replay agent: runs real disasters through the same rules", { x: 4.95, y: Y + 1.25, w: 6, h: 0.3, fontSize: 10.5, italic: true, color: MUTED });

    const rows = [
      ["Intake", "The worker's words and photo", "Finds the equipment, the hazard and three yes/no facts", "Structured facts"],
      ["Pattern", "Those facts", "Files the report; the engine links earlier reports and scores it", "Verdict and score"],
      ["Precedent", "The pattern", "Searches site rules and real investigations", "Rules and a real case"],
      ["Brief", "Everything above", "Writes the manager's brief, using memory of past decisions", "Decision brief"],
      ["Recorder", "The human decision", "Records it; tracks what is still open", "Audit trail"],
      ["Replay", "A real case", "Runs public warnings through the same rules", "When it would have acted"],
    ];
    const hd = (t) => ({ text: t, options: { bold: true, color: MUTED, fontSize: 11, fill: { color: "FFFFFF" } } });
    s.addTable([[hd("AGENT"), hd("GETS"), hd("DOES"), hd("GIVES")], ...rows.map(r => [
      { text: r[0], options: { bold: true, color: INK } }, { text: r[1] }, { text: r[2] }, { text: r[3], options: { color: BRAND.c } }])],
      { x: 0.75, y: 4.75, w: 11.85, colW: [1.5, 2.6, 5.2, 2.55], rowH: 0.3, fontFace: FONT, fontSize: 12, color: TEXT, valign: "middle",
        border: { type: "solid", color: LINE, pt: 0.75 }, margin: [0.03, 0.08, 0.03, 0.08] });
    footer(s, 4);
    s.addNotes("Inside are six agents in Microsoft Foundry, each with one job. A report goes first to Intake, which turns the words and photo into facts, and asks the worker if anything is unclear. Then it goes to Pattern, where our engine links and scores it. If it's serious, it goes on to Precedent, which finds a real case, and then to Brief, which writes it up for the manager. The manager decides, and Recorder records it. And Replay runs real disasters through the same rules.   ▶ next slide");
  }

  // 5 · Architecture
  {
    const s = pres.addSlide();
    s.background = { color: "FFFFFF" };
    header(s, "Architecture", "From a worker's phone to a manager's decision", "Every agent runs in Microsoft Foundry. Numbers come from code, never from the model.");
    const box = (x, y, w, h, title, lines, col) => {
      card(pres, s, x, y, w, h, col.t, col.r);
      T(s, title, { x: x + 0.22, y: y + 0.18, w: w - 0.44, h: 0.35, fontSize: 14.5, bold: true, color: col.c });
      T(s, lines.map((t, i) => ({ text: t, options: { bullet: { indent: 11 }, breakLine: i < lines.length - 1, paraSpaceAfter: 4 } })),
        { x: x + 0.22, y: y + 0.58, w: w - 0.44, h: h - 0.7, fontSize: 11.5, color: MUTED, valign: "top" });
    };
    box(0.75, 2.35, 2.6, 1.75, "Worker phone", ["Voice, photo or text", "Any language", "Azure AI Speech"], GOLD);
    box(0.75, 4.45, 2.6, 1.75, "Manager desk", ["Personal sign-in", "Live warnings", "Approve, downgrade or close"], GOLD);
    box(3.85, 2.35, 2.7, 3.85, "NearMiss web + engine", ["Runs on Azure Functions", "Sends reports to the agents", "Links earlier reports", "Scores with fixed rules", "Alerts the right manager", "Site code, sign-in, limits"], PLAIN);
    arrow(pres, s, 3.37, 3.2, 3.83, 3.2, FLOW);
    arrow(pres, s, 3.83, 5.3, 3.37, 5.3, FLOW);
    const FX = 7.05;
    card(pres, s, FX, 2.35, 12.6 - FX, 3.85, BLUE_T, SOFTLINE);
    T(s, "Microsoft Foundry", { x: FX + 0.22, y: 2.5, w: 4, h: 0.35, fontSize: 15, bold: true, color: BLUE_D });
    arrow(pres, s, 6.57, 4.25, 7.03, 4.25, FLOW);
    card(pres, s, FX + 0.22, 2.98, 5.1, 0.6, "FFFFFF", SOFTLINE);
    T(s, "Six agents, one workflow  ·  Microsoft Agent Framework", { x: FX + 0.4, y: 2.98, w: 4.8, h: 0.6, valign: "middle", fontSize: 12, bold: true, color: INK });
    const agents = ["Intake", "Pattern", "Precedent", "Brief", "Recorder", "Replay"];
    agents.forEach((a, i) => {
      const x = FX + 0.22 + (i % 3) * 1.72, y = 3.75 + Math.floor(i / 3) * 0.6;
      card(pres, s, x, y, 1.62, 0.5, "FFFFFF", BRAND.r);
      T(s, a, { x, y: y + 0.11, w: 1.62, h: 0.3, fontSize: 12, bold: true, color: INK, align: "center" });
    });
    const res = [["Knowledge", "7 investigations + rules"], ["Memory", "past decisions"], ["Prompt Shields", "stops tricks on the AI"], ["Traces + Evaluations", "34 tests"]];
    res.forEach(([h, d], i) => {
      const x = FX + 0.22 + (i % 2) * 2.9, y = 5.05 + Math.floor(i / 2) * 0.5;
      T(s, [{ text: h + "  ", options: { bold: true, color: INK } }, { text: d, options: { color: MUTED } }], { x, y, w: 2.65, h: 0.45, fontSize: 11 });
    });
    T(s, "All six agents use gpt-5.4-mini  ·  No keys in prompts or in the browser",
      { x: 0.75, y: 6.45, w: 11.85, h: 0.4, fontSize: 11.5, color: MUTED });
    footer(s, 5);
    s.addNotes("The phone and the manager's desk talk to our engine on Azure Functions, and the agents run in Foundry, with knowledge, memory, Prompt Shields and evaluations.   ▶ next slide");
  }

  // 6 · Human in the loop and governance
  {
    const s = pres.addSlide();
    s.background = { color: "FFFFFF" };
    header(s, "Governance", "Human in the loop", "Three things keep NearMiss safe.");
    const cols = [
      [fa.FaBook, "Knowledge", ["7 real disaster investigations", "The plant's safety rules", "Memory of past decisions"], BRAND],
      [fa.FaUsers, "People decide", ["Worker answers if unclear", "Manager decides serious cases", "Worker sees the result"], GOLD],
      [fa.FaShieldAlt, "Guardrails", ["Scores come from fixed rules", "Tricks on the AI are blocked", "Every run is recorded"], BRAND],
    ];
    for (let i = 0; i < 3; i++) {
      const x = 0.75 + i * 4.0;
      card(pres, s, x, 2.35, 3.75, 2.9);
      const col = cols[i][3];
      s.addShape(pres.shapes.OVAL, { x: x + 0.28, y: 2.55, w: 0.62, h: 0.62, fill: { color: col.t }, line: { color: col.r } });
      s.addImage({ data: await icon(cols[i][0], col.c), x: x + 0.43, y: 2.7, w: 0.32, h: 0.32 });
      T(s, cols[i][1], { x: x + 0.3, y: 3.3, w: 3.2, h: 0.4, fontSize: 18, bold: true, color: INK });
      T(s, cols[i][2].map((t, k) => ({ text: t, options: { bullet: { indent: 14 }, breakLine: k < 2, paraSpaceAfter: 10 } })),
        { x: x + 0.3, y: 3.82, w: 3.25, h: 1.4, fontSize: 15, color: TEXT, valign: "top" });
    }
    const kpis = [["33 / 34", "verdicts exactly right", BRAND], ["34 / 34", "equipment matched", BRAND], ["2", "human decision points", GOLD], ["0", "numbers written by the AI", BRAND]];
    kpis.forEach(([n, l, col], i) => {
      const x = 0.75 + i * 3.0;
      T(s, n, { x, y: 5.85, w: 2.8, h: 0.55, fontSize: 28, bold: true, color: col.c });
      T(s, l, { x, y: 6.4, w: 2.8, h: 0.3, fontSize: 12.5, color: MUTED });
    });
    footer(s, 6);
    s.addNotes("And a human is always in the loop. NearMiss learns from real investigations, but the manager decides every serious case. Scores come from fixed rules, and tricks on the AI are blocked. In testing, it got 33 out of 34 right.   ■ stop (Foundry and the demo go here)");
  }

  // 7 · Impact
  {
    const s = pres.addSlide();
    s.background = { color: "FFFFFF" };
    header(s, "Impact", "When NearMiss would have forced a decision", "The same fixed rules, run over warnings from the public record.");
    const rows = [["Itaewon, Seoul · 2022", "ACT NOW", "at the 3rd of 11 calls", "1 h 42 min", "before the crush", BRAND],
                  ["Beirut port · 2020", "ACT NOW", "at the 3rd written warning", "5 yr 8 mo", "before the explosion", BRAND],
                  ["Surfside, Florida · 2021", "ESCALATE", "at the April 2021 letter", "76 days", "before the collapse", GOLD]];
    rows.forEach(([c, verdict, what, n, when, col], i) => {
      const y = 2.4 + i * 0.95;
      s.addShape(pres.shapes.LINE, { x: 0.75, y: y - 0.12, w: 11.85, h: 0, line: { color: LINE, width: 1 } });
      T(s, c, { x: 0.75, y: y + 0.05, w: 3.6, h: 0.4, fontSize: 17, bold: true, color: INK });
      s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 4.4, y: y + 0.07, w: 1.2, h: 0.34, rectRadius: 0.08, fill: { color: col.t }, line: { color: col.r } });
      T(s, verdict, { x: 4.4, y: y + 0.07, w: 1.2, h: 0.34, fontSize: 11.5, bold: true, color: col.c, align: "center", valign: "middle", charSpacing: 1 });
      T(s, what, { x: 5.75, y: y + 0.08, w: 3.6, h: 0.4, fontSize: 15, color: TEXT });
      T(s, n, { x: 9.3, y: y - 0.02, w: 3.3, h: 0.45, fontSize: 24, bold: true, color: col.c, align: "right" });
      T(s, when, { x: 9.3, y: y + 0.43, w: 3.3, h: 0.3, fontSize: 11.5, color: MUTED, align: "right" });
    });
    T(s, "A replay shows when repeated warnings would have reached a decision-maker, not that the disaster would have been prevented.",
      { x: 0.75, y: 5.3, w: 11.85, h: 0.35, fontSize: 12, italic: true, color: FAINT });
    T(s, "Almost every disaster was reported first.", { x: 0.75, y: 5.85, w: 11.85, h: 0.5, fontSize: 24, bold: true, color: INK });
    T(s, "NearMiss makes sure someone answers.", { x: 0.75, y: 6.32, w: 11.85, h: 0.5, fontSize: 24, bold: true, color: BLUE });
    footer(s, 7);
    s.addNotes("Our Replay agent ran the real Itaewon calls through the same rules. It would have said act now an hour and forty-two minutes before the crush. Almost every disaster was reported first. NearMiss makes sure someone answers.   ▶ next slide");
  }

  // 8 · Close
  {
    const s = pres.addSlide();
    s.addImage({ data: await png(BG, 1920, 1080), x: 0, y: 0, w: W, h: 7.5 });
    s.addImage({ data: mark, x: 0.9, y: 2.2, w: 1.0, h: 1.0 });
    T(s, "NearMiss", { x: 2.15, y: 2.1, w: 7, h: 1.15, fontSize: 60, bold: true, color: "FFFFFF", valign: "middle" });
    T(s, "No safety warning goes unanswered.", { x: 0.9, y: 3.55, w: 9, h: 0.6, fontSize: 28, color: "F3D6DB" });
    T(s, "Six agents in Microsoft Foundry  ·  Microsoft Agent Framework  ·  Azure Functions  ·  Azure AI Speech",
      { x: 0.9, y: 4.45, w: 11, h: 0.4, fontSize: 15, color: "E9C9CF" });
    T(s, [{ text: "By  ", options: { color: "D9A9B2" } }, { text: "Deb Kumar Ghosh", options: { bold: true, color: "FFFFFF" } }],
      { x: 0.9, y: 5.35, w: 8, h: 0.45, fontSize: 18 });
    T(s, "MICROSOFT AGENT-A-THON  ·  LEVEL 3 ARCHITECT", { x: 0.9, y: 6.55, w: 10, h: 0.3, fontSize: 11, color: "D9A9B2", charSpacing: 2 });
    s.addNotes("Thank you.");
  }

  await pres.writeFile({ fileName: process.argv[2] || "NearMiss_Deck.pptx" });
  console.log("deck written");
}

build().catch(e => { console.error(e); process.exit(1); });
