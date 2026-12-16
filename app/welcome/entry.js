import {send} from "./bridge.js";

// Each Streamlit iframe hosts one screen for its lifetime.
async function load(args) {
  const name = args.screen === "queue" ? "queue" : args.summary ? "overview" : "welcome";
  const css = document.createElement("link");
  css.rel = "stylesheet";
  css.href = name + ".css";
  const styled = new Promise((resolve,reject) => {
    css.onload = resolve;
    css.onerror = reject;
  });
  document.head.append(css);
  if (name !== "welcome") {
    const response = await fetch("./overview.html");
    if (!response.ok) throw Error(response.status);
    document.body.innerHTML = await response.text();
    document.title = name === "queue" ? "MRA · Việc cần xử lý" : "MRA · Tổng quan";
  }
  await styled;
  const module = await import("./" + name + ".js");
  document.body.hidden = false;
  return module;
}

let screen;
window.addEventListener("message",async e => {
  if(e.source !== parent || e.data?.type !== "streamlit:render") return;
  try {
    screen ??= load(e.data.args);
    (await screen).init(e.data.args);
  } catch (error) {
    console.error(error);
    document.body.hidden = false;
    document.body.textContent = "Không thể mở giao diện. Hãy tải lại trang.";
  }
});
send("componentReady",{apiVersion:1});
send("setFrameHeight",{height:720});
