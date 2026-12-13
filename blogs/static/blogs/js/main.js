for (const button of document.querySelectorAll("[data-dismiss-message]")) {
    button.hidden = false;
    button.addEventListener("click", () => {
        const message = button.closest("[data-message]");
        const list = message.parentElement;
        message.remove();
        if (!list.children.length) {
            list.remove();
        }
    });
}

// Keep a bracketed series label together when it fits on one line.
for (const heading of document.querySelectorAll(".post-row h3 a, .article-header h1")) {
    const title = heading.textContent;
    const prefix = title.match(/^【[^】]+】/u);
    if (prefix) {
        const label = document.createElement("span");
        label.className = "title-prefix";
        label.textContent = prefix[0];
        heading.replaceChildren(label, title.slice(prefix[0].length));
    }
}

const articleToc = document.querySelector("[data-article-toc]");
if (articleToc) {
    const wideArticle = window.matchMedia("(width > 37rem)");
    articleToc.open = wideArticle.matches;
    wideArticle.addEventListener("change", (event) => {
        articleToc.open = event.matches;
    });
}
