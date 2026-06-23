const chat = document.getElementById("chat");

let currentChart = null;


function addMessage(text, type) {
    const div = document.createElement("div");
    div.classList.add("message", type);
    div.innerHTML = text;
    chat.appendChild(div);
    chat.scrollTop = chat.scrollHeight;
}


function showFileName() {
    const input = document.getElementById("fileInput");
    const fileName = document.getElementById("fileName");
    const loader = document.getElementById("fileLoader");

    if (input.files.length > 0) {
        loader.style.display = "block";
        loader.classList.remove("file-success");

        fileName.innerHTML = "Preparando archivo...";

        setTimeout(() => {
            loader.classList.add("file-success");

            fileName.innerHTML = `
                <strong>Archivo listo</strong><br>
                ${input.files[0].name}
            `;
        }, 1200);
    }
}


function renderChart(chartData) {
    if (!chartData) return;

    const canvas = document.getElementById("chartCanvas");
    const title = document.getElementById("chartTitle");
    const chartSection = document.getElementById("chartSection");

    if (!canvas) return;

    if (chartSection) {
        chartSection.style.display = "block";
    }

    title.innerText = chartData.titulo;

    if (currentChart) {
        currentChart.destroy();
    }

    currentChart = new Chart(canvas, {
        type: chartData.tipo || "bar",
        data: {
            labels: chartData.labels,
            datasets: [
                {
                    label: chartData.titulo,
                    data: chartData.values,
                    borderWidth: 2,
                    tension: 0.35
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    labels: {
                        color: "#cbd5e1"
                    }
                }
            },
            scales: {
                x: {
                    ticks: {
                        color: "#94a3b8"
                    },
                    grid: {
                        color: "rgba(255,255,255,0.05)"
                    }
                },
                y: {
                    ticks: {
                        color: "#94a3b8"
                    },
                    grid: {
                        color: "rgba(255,255,255,0.05)"
                    }
                }
            }
        }
    });
}


function esPeticionGrafica(texto) {
    const t = texto.toLowerCase();

    return (
        t.includes("grafica") ||
        t.includes("gráfica") ||
        t.includes("graficar") ||
        t.includes("grafique") ||
        t.includes("visualiza") ||
        t.includes("chart")
    );
}


async function solicitarGrafica(message) {
    try {
        const res = await fetch(
            `http://127.0.0.1:8000/chart?pregunta=${encodeURIComponent(message)}`,
            {
                method: "POST"
            }
        );

        const data = await res.json();

        if (data.grafica) {
            renderChart(data.grafica);

            addMessage(
                `
                <strong>Gráfica actualizada.</strong><br>
                Se generó la visualización solicitada.
                `,
                "bot"
            );
        } else {
            addMessage(
                "No encontré datos suficientes para generar esa gráfica.",
                "bot"
            );
        }

    } catch (error) {
        addMessage("Error generando la gráfica.", "bot");
        console.error(error);
    }
}


async function uploadFile() {
    const fileInput = document.getElementById("fileInput");

    if (fileInput.files.length === 0) {
        addMessage("Selecciona un archivo primero.", "bot");
        return;
    }

    const file = fileInput.files[0];

    const allowedExtensions = [
        ".csv",
        ".xlsx",
        ".pdf",
        ".docx"
    ];

    const isValid = allowedExtensions.some(ext =>
        file.name.toLowerCase().endsWith(ext)
    );

    if (!isValid) {
        addMessage(
            "Formato no soportado. Usa CSV, Excel, PDF o Word.",
            "bot"
        );
        return;
    }

    const formData = new FormData();
    formData.append("file", file);

    addMessage("Subiendo archivo...", "bot");

    try {
        const res = await fetch("http://127.0.0.1:8000/upload", {
            method: "POST",
            body: formData
        });

        const data = await res.json();

        if (data.error) {
            addMessage(data.error, "bot");
            return;
        }

        addMessage(
            `
            <strong>Archivo cargado correctamente.</strong><br>
            Tipo detectado: ${data.tipo}<br>
            Ahora puedes pedirme una gráfica, por ejemplo:<br>
            <em>grafica ventas por mes</em>
            `,
            "bot"
        );

    } catch (error) {
        addMessage("Error al subir archivo.", "bot");
        console.error(error);
    }
}


async function sendMessage() {
    const input = document.getElementById("message");
    const message = input.value.trim();

    if (message === "") return;

    addMessage(message, "user");
    input.value = "";

    if (esPeticionGrafica(message)) {
        await solicitarGrafica(message);
        return;
    }

    const loadingDiv = document.createElement("div");
    loadingDiv.classList.add("message", "bot");

    loadingDiv.innerHTML = `
        <div class="typing">
            <span></span>
            <span></span>
            <span></span>
        </div>
    `;

    chat.appendChild(loadingDiv);
    chat.scrollTop = chat.scrollHeight;

    try {
        const res = await fetch(
            `http://127.0.0.1:8000/chat?pregunta=${encodeURIComponent(message)}`,
            {
                method: "POST"
            }
        );

        const data = await res.json();

        loadingDiv.remove();

        addMessage(data.respuesta, "bot");

    } catch (error) {
        loadingDiv.remove();

        addMessage("Error conectando con el servidor.", "bot");

        console.error(error);
    }
}


document
    .getElementById("message")
    .addEventListener("keypress", function(event) {
        if (event.key === "Enter") {
            sendMessage();
        }
    });