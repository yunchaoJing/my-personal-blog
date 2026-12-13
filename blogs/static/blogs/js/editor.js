const editor = document.querySelector(".editor");
const source = editor.querySelector("#source");
const input = editor.elements.text;
const preview = editor.querySelector("#preview");
const output = preview.querySelector(".preview-content");
const statusLine = preview.querySelector("small");
const switches = editor.querySelector(".switches");
const narrow = window.matchMedia("(max-width: 42rem)");
let mathReady;
let revision = 0;
let timer;
let controller;
let rendering = Promise.resolve();

function loadMath() {
    if (!mathReady) {
        mathReady = new Promise((resolve, reject) => {
            const script = document.querySelector("#math-loader").content.querySelector("script");
            const loader = document.createElement("script");
            loader.integrity = script.integrity;
            loader.crossOrigin = script.crossOrigin;
            loader.src = script.src;
            loader.onload = () => resolve(window.MathJax.startup.promise);
            loader.onerror = reject;
            document.head.append(loader);
        });
    }
    return mathReady;
}

async function display(data, version) {
    if (version !== revision) return;
    window.MathJax.typesetClear?.([output]);
    // Only the authenticated renderer's sanitized article fragment enters this container.
    output.innerHTML = data.html;
    const toc = output.querySelector("details");
    if (toc) toc.open = !narrow.matches;
    statusLine.textContent = input.value.trim() ? `约 ${data.minutes} 分钟阅读` : "";
    if (data.has_math && !preview.hidden) {
        try {
            await loadMath();
            if (version === revision && !preview.hidden) {
                await window.MathJax.typesetPromise([...output.querySelectorAll(".arithmatex")]);
            }
        } catch {
            if (version === revision) statusLine.textContent = "公式加载失败，暂时显示源码";
        }
    }
}

async function refresh(version) {
    controller = new AbortController();
    try {
        const response = await fetch(editor.dataset.preview, {
            method: "POST",
            headers: { "X-CSRFToken": editor.elements.csrfmiddlewaretoken.value },
            body: new URLSearchParams({ text: input.value }),
            signal: controller.signal,
            redirect: "error",
        });
        if (!response.ok) throw new Error("Preview unavailable");
        const data = await response.json();
        rendering = rendering.catch(() => {}).then(() => display(data, version));
        await rendering;
    } catch {
        if (version === revision) statusLine.textContent = "预览失败，请检查网络和登录状态";
    }
}

function schedule(delay) {
    clearTimeout(timer);
    controller?.abort();
    revision += 1;
    if (preview.hidden) return;
    statusLine.textContent = "更新中…";
    timer = setTimeout(() => refresh(revision), delay);
}

function selectPanel(showPreview) {
    switches.hidden = !narrow.matches;
    source.hidden = narrow.matches && showPreview;
    preview.hidden = narrow.matches && !showPreview;
    for (const button of switches.children) {
        button.setAttribute("aria-pressed", (button.getAttribute("aria-controls") === "preview") === showPreview);
    }
    if (input.value || output.childNodes.length) schedule(0);
}

switches.children[0].onclick = () => selectPanel(false);
switches.children[1].onclick = () => selectPanel(true);
narrow.addEventListener("change", () => selectPanel(false));
input.addEventListener("invalid", () => selectPanel(false));
input.addEventListener("input", () => schedule(300));
input.addEventListener("keydown", (event) => {
    if (event.key === "Tab" && !event.shiftKey && !event.isComposing) {
        event.preventDefault();
        input.setRangeText("    ", input.selectionStart, input.selectionEnd, "end");
        schedule(300);
    }
});
selectPanel(false);
