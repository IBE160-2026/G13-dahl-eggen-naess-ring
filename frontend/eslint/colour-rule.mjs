// AD-19: colours live only in tokens.css. This local plugin fails on colour literals in
// .tsx and .svg files under src/: hex colours and colour functions anywhere in a string,
// and named colours in fill, stroke, color and style values. The `svg` processor turns an
// SVG file into one string per line, so the same rule checks it.

const HEX = /(?<![\w&])#(?:[0-9a-f]{8}|[0-9a-f]{6}|[0-9a-f]{3,4})(?![\w-])/i;
const COLOUR_FUNCTION = /(?<![\w-])(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch|color)\s*\(/i;

// CSS named colours (CSS Color 4). `transparent` and `currentColor` are not colours of their own.
const NAMED = new Set(
  `aliceblue antiquewhite aqua aquamarine azure beige bisque black blanchedalmond blue
  blueviolet brown burlywood cadetblue chartreuse chocolate coral cornflowerblue cornsilk
  crimson cyan darkblue darkcyan darkgoldenrod darkgray darkgreen darkgrey darkkhaki
  darkmagenta darkolivegreen darkorange darkorchid darkred darksalmon darkseagreen
  darkslateblue darkslategray darkslategrey darkturquoise darkviolet deeppink deepskyblue
  dimgray dimgrey dodgerblue firebrick floralwhite forestgreen fuchsia gainsboro ghostwhite
  gold goldenrod gray green greenyellow grey honeydew hotpink indianred indigo ivory khaki
  lavender lavenderblush lawngreen lemonchiffon lightblue lightcoral lightcyan
  lightgoldenrodyellow lightgray lightgreen lightgrey lightpink lightsalmon lightseagreen
  lightskyblue lightslategray lightslategrey lightsteelblue lightyellow lime limegreen linen
  magenta maroon mediumaquamarine mediumblue mediumorchid mediumpurple mediumseagreen
  mediumslateblue mediumspringgreen mediumturquoise mediumvioletred midnightblue mintcream
  mistyrose moccasin navajowhite navy oldlace olive olivedrab orange orangered orchid
  palegoldenrod palegreen paleturquoise palevioletred papayawhip peachpuff peru pink plum
  powderblue purple rebeccapurple red rosybrown royalblue saddlebrown salmon sandybrown
  seagreen seashell sienna silver skyblue slateblue slategray slategrey snow springgreen
  steelblue tan teal thistle tomato turquoise violet wheat white whitesmoke yellow
  yellowgreen`.split(/\s+/),
);

// JSX attributes whose value is a colour, and those whose value can never be one.
const COLOUR_ATTRIBUTES = new Set([
  "fill",
  "stroke",
  "color",
  "stopColor",
  "floodColor",
  "lightingColor",
]);
const NON_COLOUR_ATTRIBUTES = new Set(["href", "xlinkHref", "id", "htmlFor", "to", "key"]);
const SVG_COLOUR_ATTRIBUTE =
  /\b(fill|stroke|color|stop-color|flood-color|lighting-color|style)\s*=\s*(["'])(.*?)\2/gi;

// Custom-property names (`var(--color-coral)`, `--sc-hoodie`) are token references, not
// colours: drop them before looking for named colours. A var() fallback still counts.
function namedColourIn(value) {
  return value
    .replace(/--[\w-]+/g, " ")
    .toLowerCase()
    .split(/[^a-z]+/)
    .find((word) => NAMED.has(word));
}

/** Drops fragment references (`url(#id)`, quoted or not, `href="#id"`) and aria-* text, so they don't read
 *  as hex. */
function withoutReferences(value) {
  return value
    .replace(/url\(\s*["']?#[^)]*\)/gi, "url()")
    .replace(/href\s*=\s*(["'])#[^"']*\1/gi, "href=$1$1")
    .replace(/\baria-[\w-]+\s*=\s*(["'])[^"']*\1/gi, "");
}

function jsxAttributeOf(node) {
  for (let current = node.parent; current; current = current.parent) {
    if (current.type === "JSXAttribute") return current;
    if (current.type === "JSXElement" || current.type === "Program") return null;
  }
  return null;
}

function attributeName(attribute) {
  const { name } = attribute;
  return name.type === "JSXNamespacedName" ? `${name.namespace.name}:${name.name.name}` : name.name;
}

const rule = {
  meta: {
    type: "problem",
    docs: { description: "Colours come only from tokens.css (AD-19)." },
    schema: [],
    messages: {
      hex: "Hex colour «{{value}}»: use a colour token from tokens.css (AD-19).",
      fn: "Colour function «{{value}}»: use a colour token from tokens.css (AD-19).",
      named: "Named colour «{{value}}»: use a colour token from tokens.css (AD-19).",
    },
  },
  create(context) {
    const isSvg = /\.svg[/\\]\d+_?[^/\\]*$/.test(context.filename);

    function check(node, raw) {
      if (typeof raw !== "string" || raw.length === 0) return;
      const value = withoutReferences(raw);

      if (isSvg) {
        const hex = HEX.exec(value);
        if (hex) return context.report({ node, messageId: "hex", data: { value: hex[0] } });
        const fn = COLOUR_FUNCTION.exec(value);
        if (fn) return context.report({ node, messageId: "fn", data: { value: fn[0] } });
        for (const match of value.matchAll(SVG_COLOUR_ATTRIBUTE)) {
          const named = namedColourIn(match[3]);
          if (named) return context.report({ node, messageId: "named", data: { value: named } });
        }
        return;
      }

      const attribute = jsxAttributeOf(node);
      const name = attribute ? attributeName(attribute) : null;
      if (name && (NON_COLOUR_ATTRIBUTES.has(name) || name.startsWith("aria-"))) return;

      const hex = HEX.exec(value);
      if (hex) return context.report({ node, messageId: "hex", data: { value: hex[0] } });
      const fn = COLOUR_FUNCTION.exec(value);
      if (fn) return context.report({ node, messageId: "fn", data: { value: fn[0] } });
      if (name && (COLOUR_ATTRIBUTES.has(name) || name === "style")) {
        const named = namedColourIn(value);
        if (named) context.report({ node, messageId: "named", data: { value: named } });
      }
    }

    return {
      Literal(node) {
        check(node, node.value);
      },
      TemplateElement(node) {
        check(node, node.value.cooked ?? node.value.raw);
      },
    };
  },
};

// SVG → `export const svg = [ "line 1", "line 2", … ];`, one line per source line.
const PREFIX = "export const svg = [";
const svgProcessor = {
  meta: { name: "lifemode/svg" },
  preprocess(text) {
    const lines = text.split(/\r?\n/).map((line) => `${JSON.stringify(line)},`);
    return [{ text: `${PREFIX}${lines.join("\n")}];\n`, filename: "0_svg.js" }];
  },
  postprocess(messages) {
    return messages
      .flat()
      .map((message) =>
        message.line === 1
          ? { ...message, column: Math.max(1, message.column - PREFIX.length) }
          : message,
      );
  },
  supportsAutofix: false,
};

const plugin = {
  meta: { name: "lifemode" },
  rules: { "no-colour-literals": rule },
  processors: { svg: svgProcessor },
};

export default plugin;
