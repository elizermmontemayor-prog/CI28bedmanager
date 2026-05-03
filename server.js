const http = require("http");
const fs = require("fs/promises");
const path = require("path");

const PORT = Number(process.env.PORT || 3000);
const ROOT = __dirname;
const DATA_DIR = path.join(ROOT, "data");
const DATA_FILE = path.join(DATA_DIR, "reservations.json");
const clients = new Set();

function startOfDay(date) {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate());
}

function parseInputDate(value) {
  const [year, month, day] = String(value).split("-").map(Number);
  return new Date(year, month - 1, day);
}

function isActiveReservation(reservation) {
  return parseInputDate(reservation.endDate) >= startOfDay(new Date());
}

function sanitizeReservations(items) {
  if (!Array.isArray(items)) {
    return [];
  }

  return items.filter((item) =>
    item &&
    typeof item.name === "string" &&
    typeof item.startDate === "string" &&
    typeof item.endDate === "string" &&
    Number.isFinite(Number(item.duration))
  ).map((item) => ({
    id: typeof item.id === "string" ? item.id : crypto.randomUUID(),
    name: item.name,
    contact: typeof item.contact === "string" ? item.contact : "",
    startDate: item.startDate,
    endDate: item.endDate,
    duration: Number(item.duration)
  })).filter(isActiveReservation).sort((a, b) => a.startDate.localeCompare(b.startDate));
}

async function readReservations() {
  try {
    const content = await fs.readFile(DATA_FILE, "utf8");
    const reservations = sanitizeReservations(JSON.parse(content));
    await writeReservations(reservations, false);
    return reservations;
  } catch (error) {
    if (error.code === "ENOENT") {
      return [];
    }
    throw error;
  }
}

async function writeReservations(reservations, shouldBroadcast = true) {
  await fs.mkdir(DATA_DIR, { recursive: true });
  const cleanReservations = sanitizeReservations(reservations);
  await fs.writeFile(DATA_FILE, JSON.stringify(cleanReservations, null, 2));

  if (shouldBroadcast) {
    broadcast(cleanReservations);
  }

  return cleanReservations;
}

function broadcast(reservations) {
  const payload = "data: " + JSON.stringify({ reservations }) + "\n\n";
  for (const client of clients) {
    client.write(payload);
  }
}

function sendJson(response, statusCode, data) {
  response.writeHead(statusCode, {
    "Content-Type": "application/json",
    "Cache-Control": "no-store"
  });
  response.end(JSON.stringify(data));
}

async function readRequestBody(request) {
  let body = "";
  for await (const chunk of request) {
    body += chunk;
    if (body.length > 1_000_000) {
      throw new Error("Request body is too large.");
    }
  }
  return body;
}

async function serveIndex(response) {
  const html = await fs.readFile(path.join(ROOT, "index.html"), "utf8");
  response.writeHead(200, {
    "Content-Type": "text/html; charset=utf-8",
    "Cache-Control": "no-store"
  });
  response.end(html);
}

async function handleRequest(request, response) {
  const url = new URL(request.url, "http://localhost");

  if (request.method === "GET" && (url.pathname === "/" || url.pathname === "/index.html")) {
    await serveIndex(response);
    return;
  }

  if (request.method === "GET" && url.pathname === "/api/reservations") {
    sendJson(response, 200, await readReservations());
    return;
  }

  if (request.method === "PUT" && url.pathname === "/api/reservations") {
    const body = await readRequestBody(request);
    const reservations = await writeReservations(JSON.parse(body || "[]"));
    sendJson(response, 200, reservations);
    return;
  }

  if (request.method === "GET" && url.pathname === "/api/events") {
    response.writeHead(200, {
      "Content-Type": "text/event-stream",
      "Cache-Control": "no-store",
      "Connection": "keep-alive"
    });
    clients.add(response);
    response.write("data: " + JSON.stringify({ reservations: await readReservations() }) + "\n\n");
    request.on("close", () => {
      clients.delete(response);
    });
    return;
  }

  response.writeHead(404, { "Content-Type": "text/plain; charset=utf-8" });
  response.end("Not found");
}

const server = http.createServer((request, response) => {
  handleRequest(request, response).catch((error) => {
    console.error(error);
    sendJson(response, 500, { error: "Server error" });
  });
});

server.listen(PORT, () => {
  console.log("CI Bed Manager running at http://localhost:" + PORT);
});
