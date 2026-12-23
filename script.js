
const form = document.querySelector("#command-form");
const input = document.querySelector("#command-input");
const output = document.querySelector("#output");
const runButton = document.querySelector("#run-button");

const documentation = document.querySelector("#documentation");
const documentationTitle = document.querySelector("#documentation-title");
const documentationContent = document.querySelector("#documentation-content");

function displayOutput(command, result, failed = false) {
    output.replaceChildren();

    const commandLine = document.createElement("div");
    commandLine.textContent = `$ ${command}`;

    const resultElement = document.createElement("div");
    resultElement.textContent = result || "(No output)";
    if (failed) resultElement.classList.add("error");

    output.append(commandLine, resultElement);
}

form.addEventListener("submit", async (event) => {
    event.preventDefault();

    const command = input.value.trim();
    if (!command) return;

    runButton.disabled = true;
    runButton.textContent = "Running...";

    try {
        const response = await fetch("/api/run", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ command })
        });

        const result = await response.json();

        displayOutput(
            command,
            result.output || result.error || "Command completed.",
            !response.ok || result.exit_code !== 0
        );

    } catch (error) {
        displayOutput(
            command,
            `Unable to connect to Toolstash: ${error.message}`,
            true
        );
    } finally {
        runButton.disabled = false;
        runButton.textContent = "Run";
        input.focus();
    }
});

// DOCUMENTATION

async function loadDocumentation(type) {
    documentation.classList.remove("hidden");
    documentationTitle.textContent =
        type === "scripts" ? "Available scripts" : "Command reference";

    documentationContent.textContent = "Loading...";

    try {
        const response = await fetch("/api/docs");

        if (!response.ok) {
            throw new Error("Unable to load documentation.");
        }

        const data = await response.json();
        const groups = type === "scripts" ? data.scripts : data.commands;

        documentationContent.replaceChildren();

        for (const [category, items] of Object.entries(groups || {})) {
            const heading = document.createElement("h3");
            heading.textContent = category;
            documentationContent.append(heading);

            const list = document.createElement("ul");

            for (const item of items) {
                const entry = document.createElement("li");

                const name = document.createElement("strong");
                name.textContent = item.name || item.title || "Unnamed";

                const description = document.createElement("p");
                description.textContent = item.description || "";

                entry.append(name, description);

                if (type === "commands" && item.usage) {
                    const usage = document.createElement("p");
                    usage.textContent = `Usage: ${item.usage}`;
                    entry.append(usage);
                }

                list.append(entry);
            }

            documentationContent.append(list);
        }

    } catch (error) {
        documentationContent.textContent = error.message;
    }
}

document.querySelectorAll("[data-view]").forEach(button => {
    button.addEventListener("click", () => {
        loadDocumentation(button.dataset.view);
    });
});

document.querySelector("#close-docs").addEventListener("click", () => {
    documentation.classList.add("hidden");
});
