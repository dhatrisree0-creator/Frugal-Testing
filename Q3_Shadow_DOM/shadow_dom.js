function findElements(root, role) {
    let results = [];

    const elements = root.querySelectorAll("*");

    for (const element of elements) {
        if (element.getAttribute("role") === role) {
            results.push(element);
        }

        if (element.shadowRoot) {
            results.push(
                ...findElements(element.shadowRoot, role)
            );
        }
    }

    return results;
}

console.log(findElements(document, "button"));