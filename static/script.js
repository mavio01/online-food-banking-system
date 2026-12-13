
function confirmDelete() {
    return confirm(
        "Are you sure you want to delete this record?"
    );
}

function confirmDistribution() {
    return confirm(
        "Are you sure you want to distribute this food?"
    );
}

// Load saved theme
const savedTheme = localStorage.getItem("theme") || "light";

document.documentElement.setAttribute(
    "data-theme", savedTheme
);

// Switch between dark and light mode
function toggleTheme() {

    const currentTheme =
        document.documentElement.getAttribute("data-theme");

    const newTheme =
        currentTheme === "dark" ? "light" : "dark";

    document.documentElement.setAttribute(
        "data-theme", newTheme
    );

    localStorage.setItem("theme", newTheme);

    updateThemeButton();
    updateChartTheme();
}

// Update button appearance
function updateThemeButton() {

    const button = document.getElementById("themeToggle");

    const isDark =
        document.documentElement.getAttribute("data-theme") === "dark";

    if (button) {
        button.textContent =
            isDark ? "☀️ Light Mode" : "🌙 Dark Mode";
    }
}

// Update analytics chart colours
function updateChartTheme() {

    if (typeof Chart === "undefined") {
        return;
    }

    const isDark =
        document.documentElement.getAttribute("data-theme") === "dark";

    const textColor = isDark ? "#cbd5e1" : "#71847c";
    const gridColor = isDark ? "#334155" : "#e3ebe7";

    Object.values(Chart.instances).forEach(chart => {

        chart.options.color = textColor;

        if (chart.options.plugins.legend) {
            chart.options.plugins.legend.labels.color = textColor;
        }

        Object.values(chart.options.scales || {}).forEach(scale => {
            scale.ticks.color = textColor;
            scale.grid.color = gridColor;
        });

        if (chart.config.type === "doughnut") {
            chart.data.datasets.forEach(dataset => {
                dataset.borderColor =
                    isDark ? "#1e293b" : "#ffffff";
            });
        }

        chart.update();
    });
}

document.addEventListener("DOMContentLoaded", function () {

    console.log("FoodBank Connect is running.");

    updateThemeButton();
    updateChartTheme();

    const button = document.getElementById("themeToggle");

    if (button) {
        button.addEventListener("click", toggleTheme);
    }

});
