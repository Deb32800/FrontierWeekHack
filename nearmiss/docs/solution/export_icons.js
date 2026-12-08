// Exports the deck's Font Awesome icons as PNGs for the document figures.
// Run: NODE_PATH=../../deck/node_modules node export_icons.js
const React = require("react");
const ReactDOMServer = require("react-dom/server");
const sharp = require("sharp");
const fa = require("react-icons/fa");
const path = require("path");

const NAMES = ["FaRegFileAlt", "FaEyeSlash", "FaUserSlash", "FaCommentSlash", "FaMobileAlt", "FaLink", "FaClipboardCheck",
  "FaBookOpen", "FaUserCheck", "FaBook", "FaUsers", "FaShieldAlt", "FaEye", "FaFlask", "FaLaptop", "FaServer", "FaMicrophone",
  "FaDatabase", "FaBrain", "FaChartLine", "FaLock", "FaUserShield", "FaHistory", "FaCloud"];
const COLORS = { brand: "#7F1D2D", gold: "#A16207", white: "#FFFFFF", grey: "#6E686A" };

(async () => {
  for (const name of NAMES) {
    for (const [key, color] of Object.entries(COLORS)) {
      const svg = ReactDOMServer.renderToStaticMarkup(React.createElement(fa[name], { color, size: "256" }));
      await sharp(Buffer.from(svg)).resize(256, 256).png().toFile(path.join(__dirname, "figures", "icons", `${name}_${key}.png`));
    }
  }
  console.log("icons written");
})();
