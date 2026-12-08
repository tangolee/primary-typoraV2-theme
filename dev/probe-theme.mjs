// Reads the running Typora 2 renderer over the Chrome DevTools protocol and
// reports what the compiled theme actually did: which theme is active, the
// document's computed colours and fonts, the values Typora generated for the
// custom [vars], and every warning the renderer printed about the theme.
//
// Usage:  node dev/probe-theme.mjs [port]

const port = process.argv[2] ?? '9333';

async function targets() {
  const res = await fetch(`http://127.0.0.1:${port}/json/list`);
  return res.json();
}

function pick(list) {
  const pages = list.filter((t) => t.type === 'page' && t.webSocketDebuggerUrl);
  return (
    pages.find((t) => /demo\.md|index\.html/.test(t.url) && !/settings\.html/.test(t.url)) ??
    pages[0]
  );
}

const EXPR = `(() => {
  const doc = document.querySelector('.ty-document');
  const html = document.documentElement;
  const cs = doc ? getComputedStyle(doc) : null;
  const root = getComputedStyle(html);
  const val = (name) => root.getPropertyValue(name).trim();
  const blocks = {};
  for (const sel of ['.md-h1', '.md-blockquote', '.md-fences', '.md-table', '.md-alert', '.md-toc', '.md-list-item', '.md-hr']) {
    blocks[sel] = document.querySelectorAll(sel).length;
  }
  const fences = document.querySelector('.md-fences');
  const alert = document.querySelector('.md-alert');
  return {
    theme: html.dataset.tyTheme,
    appearance: html.dataset.appearance,
    colorScheme: root.colorScheme,
    doc: cs && {
      color: cs.color,
      background: cs.backgroundColor,
      fontFamily: cs.fontFamily.slice(0, 60),
      fontSize: cs.fontSize,
      lineHeight: cs.lineHeight,
      fontWeight: cs.fontWeight,
      maxWidth: cs.maxWidth,
      backgroundImage: cs.backgroundImage.slice(0, 120)
    },
    tokens: {
      '--color-bg': val('--color-bg'),
      '--color-text': val('--color-text'),
      '--color-accent': val('--color-accent'),
      '--ty-body-font': val('--ty-body-font').slice(0, 40),
      '--font-mono': val('--font-mono').slice(0, 40),
      '--ty-content-width': val('--ty-content-width'),
      '--theme-paper-dots': val('--theme-paper-dots'),
      '--theme-paper-grid': val('--theme-paper-grid'),
      '--theme-callout-tint': val('--theme-callout-tint'),
      '--theme-alert-note': val('--theme-alert-note'),
      '--theme-tag-ink': val('--theme-tag-ink'),
      '--theme-italic-ink': val('--theme-italic-ink')
    },
    blocks,
    fence: fences && {
      background: getComputedStyle(fences).backgroundColor,
      radius: getComputedStyle(fences).borderRadius,
      fontFamily: getComputedStyle(fences).fontFamily.slice(0, 40)
    },
    alert: alert && {
      background: getComputedStyle(alert).backgroundColor,
      radius: getComputedStyle(alert).borderRadius
    }
  };
})()`;

const messages = [];
const warnings = [];

const target = pick(await targets());
if (!target) {
  console.error('no page target found — is Typora running with --remote-debugging-port?');
  process.exit(1);
}

const ws = new WebSocket(target.webSocketDebuggerUrl);
let id = 0;
const pending = new Map();
const send = (method, params = {}) =>
  new Promise((resolve, reject) => {
    const msgId = ++id;
    pending.set(msgId, { resolve, reject });
    ws.send(JSON.stringify({ id: msgId, method, params }));
  });

ws.addEventListener('message', (ev) => {
  const msg = JSON.parse(ev.data);
  if (msg.id && pending.has(msg.id)) {
    const { resolve, reject } = pending.get(msg.id);
    pending.delete(msg.id);
    msg.error ? reject(new Error(msg.error.message)) : resolve(msg.result);
    return;
  }
  if (msg.method === 'Runtime.consoleAPICalled' || msg.method === 'Log.entryAdded') {
    const text =
      msg.method === 'Log.entryAdded'
        ? `${msg.params.entry.level}: ${msg.params.entry.text}`
        : `${msg.params.type}: ${msg.params.args.map((a) => a.value ?? a.description ?? '').join(' ')}`;
    messages.push(text);
    if (/theme|primary|warning|error/i.test(text)) warnings.push(text);
  }
});

await new Promise((resolve, reject) => {
  ws.addEventListener('open', resolve, { once: true });
  ws.addEventListener('error', reject, { once: true });
});

await send('Runtime.enable');
await send('Log.enable');

// Re-apply the theme so its compile warnings are captured in this session.
await send('Runtime.evaluate', {
  expression: `(() => {
    const before = document.documentElement.dataset.appearance;
    document.documentElement.dataset.appearance = before === 'dark' ? 'light' : 'dark';
    document.documentElement.dataset.appearance = before;
    return before;
  })()`
});

const { result } = await send('Runtime.evaluate', { expression: EXPR, returnByValue: true });
console.log(JSON.stringify({ target: target.url, ...result.value }, null, 2));

if (warnings.length) {
  console.log('\n--- renderer messages mentioning theme/primary ---');
  for (const w of warnings.slice(-25)) console.log(w);
} else {
  console.log('\nno renderer warnings mentioning the theme');
}

ws.close();
