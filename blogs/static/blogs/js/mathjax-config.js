window.MathJax = {
    loader: { load: ["ui/safe"] },
    startup: {
        elements: [".article-text .arithmatex"],
        typeset: !document.querySelector("#math-loader"),
    },
    tex: {
        packages: ["base", "ams"],
        processEscapes: false,
        processEnvironments: false,
        processRefs: false,
    },
    options: {
        safeOptions: {
            allow: { URLs: "none", classes: "none", cssIDs: "none", styles: "none" },
        },
    },
    output: { displayOverflow: "scroll" },
};
