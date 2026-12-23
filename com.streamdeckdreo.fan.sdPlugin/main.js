const { execFile, spawn } = require("node:child_process");
const path = require("node:path");
const py = path.join(
  process.env.LOCALAPPDATA,
  "StreamDeckDreo",
  "venv",
  "Scripts",
  "python.exe",
);
const arg = (k) => process.argv[process.argv.indexOf("-" + k) + 1];
const ws = new WebSocket("ws://127.0.0.1:" + arg("port"));
const send = (o) => {
  if (ws.readyState === 1) ws.send(JSON.stringify(o));
};
ws.onopen = () =>
  send({ event: arg("registerEvent"), uuid: arg("pluginUUID") });
ws.onclose = () => process.exit();
ws.onerror = () => process.exit(1);
let queue = Promise.resolve(),
  setup;
function run(file, cmd, data = {}) {
  return new Promise((resolve, reject) => {
    const p = execFile(
      py,
      ["-E", "-s", "-B", path.join(__dirname, file), cmd],
      { windowsHide: true, timeout: 60000 },
      (err, out) => {
        if (err) return reject(err);
        try {
          resolve(JSON.parse(out || "{}"));
        } catch (e) {
          reject(e);
        }
      },
    );
    p.stdin.on("error", () => {});
    p.stdin.end(JSON.stringify(data));
  });
}
ws.onmessage = (e) => {
  const { event, context, action, payload = {} } = JSON.parse(e.data);
  if (event === "sendToPlugin") {
    const reply = (data) =>
      send({
        event: "sendToPropertyInspector",
        action,
        context,
        payload: data,
      });
    if (payload.cmd === "setup") {
      if (!setup) {
        setup = spawn(
          path.join(path.dirname(py), "pythonw.exe"),
          ["-E", "-s", "-B", path.join(__dirname, "setup.py")],
          { stdio: "ignore" },
        );
        setup.on("error", () => reply({ error: true }));
        setup.on("close", () => {
          setup = null;
        });
      }
    } else if (
      ["describe", "position", "snapshot", "direction"].includes(payload.cmd)
    ) {
      run("control.py", payload.cmd)
        .then(reply)
        .catch(() => reply({ error: true }));
    }
    return;
  }
  if (event !== "keyDown") return;
  if (action !== "com.streamdeckdreo.fan.custom") return;
  const custom = payload.settings?.custom;
  queue = queue.then(async () => {
    try {
      if (!custom) throw new Error("Unconfigured button");
      await run("control.py", "apply", custom);
      send({ event: "showOk", context });
    } catch {
      send({ event: "showAlert", context });
    }
  });
};
