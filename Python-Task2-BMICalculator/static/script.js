const $ = (id) => document.getElementById(id);
let chart = null;

// Coloured health bands behind the graph line
const bands = {
  id: "bands",
  beforeDraw(chart) {
    const { ctx, chartArea, scales } = chart;
    const zones = [[0, 18.5, "#1E88E5"], [18.5, 25, "#2E9E4F"], [25, 30, "#F59E0B"], [30, 100, "#D32F2F"]];
    zones.forEach(([from, to, color]) => {
      const top = Math.max(scales.y.getPixelForValue(to), chartArea.top);
      const bottom = Math.min(scales.y.getPixelForValue(from), chartArea.bottom);
      if (bottom > top) {
        ctx.save();
        ctx.globalAlpha = 0.13;
        ctx.fillStyle = color;
        ctx.fillRect(chartArea.left, top, chartArea.right - chartArea.left, bottom - top);
        ctx.restore();
      }
    });
  }
};

function showNote(text, type) {
  $("note").textContent = text;
  $("note").className = "note " + type;
  $("note").hidden = !text;
}

async function loadUsers() {
  const users = await (await fetch("/api/users")).json();
  $("users").innerHTML = "";
  users.forEach((u) => {
    const option = document.createElement("option");
    option.value = u;
    $("users").appendChild(option);
  });
}

async function calculate(save) {
  showNote("", "");
  const response = await fetch("/api/calculate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      name: $("name").value,
      weight: $("weight").value,
      height: $("height").value,
      save: save
    })
  });
  const data = await response.json();

  if (!response.ok) {
    $("result").hidden = true;
    showNote(data.error, "error");
    return;
  }

  // show result
  $("result").hidden = false;
  $("result").className = "card result " + data.category.toLowerCase();
  $("number").textContent = data.bmi.toFixed(1);
  $("badge").textContent = data.category;

  // slide the marker in
  $("marker").style.left = "0%";
  $("marker").offsetWidth;                      // restart the animation
  $("marker").style.left = data.position + "%";

  if (save) {
    showNote("Saved for " + $("name").value.trim(), "ok");
    loadUsers();
    loadHistory();
  }
}

async function loadHistory() {
  const name = $("name").value.trim();
  if (!name) {
    showNote("Enter a user name to see history.", "error");
    return;
  }
  const data = await (await fetch("/api/history?name=" + encodeURIComponent(name))).json();
  const rows = data.rows;

  $("history").hidden = false;
  $("history-title").textContent = "History for " + name;
  $("chart-area").hidden = rows.length === 0;
  $("empty").hidden = rows.length > 0;

  if (data.change === null) {
    $("change").hidden = true;
  } else {
    $("change").hidden = false;
    $("change").textContent = (data.change > 0 ? "+" : "") + data.change.toFixed(2) + " BMI since first record";
  }

  if (rows.length === 0) return;

  // table (newest first)
  $("rows").innerHTML = [...rows].reverse().map((r) =>
    `<tr>
       <td>${r.date}</td>
       <td>${r.weight} kg</td>
       <td>${r.height} m</td>
       <td><strong>${r.bmi.toFixed(2)}</strong></td>
       <td><span class="pill ${r.category.toLowerCase()}">${r.category}</span></td>
     </tr>`).join("");

  // graph (oldest first)
  if (chart) chart.destroy();
  chart = new Chart($("trend"), {
    type: "line",
    plugins: [bands],
    data: {
      labels: rows.map((r) => r.date.slice(0, 10)),
      datasets: [{
        data: rows.map((r) => r.bmi),
        borderColor: "#14213D",
        backgroundColor: "#fff",
        borderWidth: 3,
        pointRadius: 6,
        pointBorderWidth: 3,
        pointBorderColor: "#14213D",
        tension: 0.3
      }]
    },
    options: {
      plugins: { legend: { display: false } },
      scales: { y: { suggestedMin: 15, suggestedMax: 35, title: { display: true, text: "BMI" } } }
    }
  });
}

// buttons
$("form").addEventListener("submit", (e) => { e.preventDefault(); calculate(false); });
$("save").addEventListener("click", () => calculate(true));
$("show-history").addEventListener("click", loadHistory);

loadUsers();
