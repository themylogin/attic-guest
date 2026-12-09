let followBottom = true;

function scroller() {
  return document.getElementById("scroller");
}

document.addEventListener("DOMContentLoaded", () => {
  if (scroller()) {
    scroller().scrollTop = scroller().scrollHeight;
  }
});

document.addEventListener("keydown", (event) => {
  const field = event.target;
  if (!(field instanceof HTMLTextAreaElement) || event.key !== "Enter" || event.shiftKey || event.isComposing) {
    return;
  }
  event.preventDefault();
  if (field.value.trim()) {
    field.form.requestSubmit();
  }
});

document.addEventListener("input", (event) => {
  const field = event.target;
  if (field instanceof HTMLTextAreaElement) {
    field.style.height = "auto";
    field.style.height = `${field.scrollHeight}px`;
  }
});

document.addEventListener("htmx:sseBeforeMessage", (message) => {
  const id = message.detail.lastEventId;
  if (message.detail.type === "append" && id && document.getElementById(`event-${id}`)) {
    message.preventDefault();
    return;
  }
  followBottom = scroller().scrollHeight - scroller().scrollTop - scroller().clientHeight < 40;
});

document.addEventListener("htmx:sseMessage", () => {
  if (followBottom) {
    scroller().scrollTop = scroller().scrollHeight;
  }
});
