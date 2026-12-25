"use strict";

const el = id => document.getElementById(id);
const photo = el("photo");
const video = el("video");
let state = JSON.parse(document.body.dataset.state);
let busy = false;
let lastAction = -Infinity;
let objectUrl;

function controls(locked) {
  busy = locked;
  el("skip").disabled = el("select").disabled = busy || !state.name;
  el("undo").disabled = busy || !state.reviewed;
}

function fileSize(bytes) {
  if (bytes === null) return "File unavailable";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1048576) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1048576).toFixed(1)} MB`;
}

function showVideo(url, size) {
  let converted = false;
  const message = el("message");
  video.muted = true;
  video.onloadedmetadata = () => {
    // Some browsers accept the audio track but cannot decode the video.
    if (!video.videoWidth) return video.onerror();
    el("details").textContent = `${video.videoWidth} × ${video.videoHeight} · ${fileSize(size)}`;
    message.hidden = true;
    video.hidden = false;
  };
  video.onerror = () => {
    video.hidden = true;
    message.hidden = false;
    if (!converted) {
      converted = true;
      video.src = `${url}?convert=1`;
    } else {
      message.textContent = "Preview unavailable. You can still skip this file.";
    }
  };
  video.src = url;
}

async function display() {
  const {name, total, reviewed, selected, skipped, revision, size} = state;
  photo.hidden = true;
  photo.removeAttribute("src");
  if (video.hasAttribute("src")) {
    video.onloadedmetadata = video.onerror = null;
    video.hidden = true;
    video.pause();
    video.removeAttribute("src");
    video.load();
  }
  if (objectUrl) URL.revokeObjectURL(objectUrl);
  objectUrl = null;
  el("selected").textContent = selected;
  el("skipped").textContent = skipped;
  el("position").textContent = `${Math.min(reviewed + 1, total)} / ${total}`;
  el("progress").max = total || 1;
  el("progress").value = reviewed;
  el("name").textContent = el("name").title = name || "";
  el("details").textContent = name ? fileSize(size) : "";
  el("summary").hidden = !!name;
  el("message").hidden = !name;
  if (!name) {
    document.querySelector("h1").textContent = total ? "Review complete" : "No images or videos found";
    el("counts").textContent = `${total} total · ${reviewed} reviewed · ${selected} selected · ${skipped} skipped`;
    el("destination").textContent = state.destination;
    return;
  }
  el("message").textContent = "Loading…";
  try {
    const url = `/preview/${revision}`;
    if (state.video) return showVideo(url, size);
    let dimensions;
    if (/\.svg$/i.test(name)) {
      // Keep SVGs under the server's sandbox policy, even if opened separately.
      photo.src = url;
    } else {
      const response = await fetch(url);
      if (!response.ok) throw new Error();
      dimensions = response.headers.get("X-Resolution");
      objectUrl = URL.createObjectURL(await response.blob());
      photo.src = objectUrl;
    }
    await photo.decode();
    dimensions ||= `${photo.naturalWidth}x${photo.naturalHeight}`;
    el("details").textContent = `${dimensions.replace("x", " × ")} · ${fileSize(size)}`;
    el("message").hidden = true;
    photo.hidden = false;
  } catch {
    el("message").textContent = "Preview unavailable. You can still skip this file.";
  }
}

async function act(action) {
  const now = performance.now();
  if (busy || el(action).disabled || now - lastAction < 260) return;
  lastAction = now;
  controls(true);
  el("error").textContent = "";
  try {
    const response = await fetch("/action", {
      method: "POST",
      headers: {"Content-Type": "application/json", "X-PhotoSelect": document.body.dataset.token},
      body: JSON.stringify({action, revision: state.revision, name: state.name})
    });
    const result = await response.json();
    if (!response.ok) {
      el("error").textContent = result.error;
      return;
    }
    state = result;
    await display();
  } catch {
    el("error").textContent = "Could not confirm action. Reload to check your progress.";
  } finally {
    controls(false);
  }
}

async function fullscreen() {
  try {
    if (document.fullscreenElement) await document.exitFullscreen();
    else await document.documentElement.requestFullscreen();
  } catch {
    el("error").textContent = "Fullscreen is unavailable in this browser.";
  }
}

for (const action of ["skip", "select", "undo"]) {
  el(action).onclick = event => {
    if (event.detail <= 1) act(action);
  };
}
el("fullscreen").onclick = fullscreen;
document.addEventListener("keydown", event => {
  if (event.altKey || event.metaKey || event.shiftKey) return;
  const key = event.key.toLowerCase();
  const action = event.ctrlKey ? (key === "z" && "undo") :
    {arrowleft: "skip", arrowright: "select", backspace: "undo"}[key];
  if (action) {
    event.preventDefault();
    if (!event.repeat) act(action);
  } else if (!event.ctrlKey && !event.repeat &&
             (key === "f" || (key === "escape" && document.fullscreenElement))) {
    fullscreen();
  }
});
controls(true);
display().finally(() => controls(false));
