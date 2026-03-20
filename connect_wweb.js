/**
 * WhatsApp Connection using whatsapp-web.js (Alternative Library)
 * Uses Puppeteer to simulate WhatsApp Web
 *
 * Run: node connect_wweb.js
 */

const { Client, LocalAuth } = require("whatsapp-web.js");
const qrcode = require("qrcode-terminal");
const fs = require("fs");
const path = require("path");

const SESSION_PATH = path.join(__dirname, "sessions", "wweb");

console.log("╔══════════════════════════════════════════════════════════════╗");
console.log("║      TAM STORE BOT - WhatsApp Web.js Connection              ║");
console.log("║      (Alternative Library with Puppeteer)                    ║");
console.log("╚══════════════════════════════════════════════════════════════╝");
console.log("");
console.log("📁 Session path:", SESSION_PATH);
console.log("");

// Ensure session directory exists
if (!fs.existsSync(SESSION_PATH)) {
  fs.mkdirSync(SESSION_PATH, { recursive: true });
}

// Create client with local authentication
const client = new Client({
  authStrategy: new LocalAuth({
    dataPath: SESSION_PATH,
  }),
  puppeteer: {
    headless: true,
    args: [
      "--no-sandbox",
      "--disable-setuid-sandbox",
      "--disable-dev-shm-usage",
      "--disable-accelerated-2d-canvas",
      "--no-first-run",
      "--no-zygote",
      "--single-process",
      "--disable-gpu",
    ],
  },
  webVersionCache: {
    type: "remote",
    remotePath:
      "https://raw.githubusercontent.com/nicedayyyy/nicedayyyy.github.io/master/whatsapp-web-version.json",
  },
});

// QR Code event
client.on("qr", (qr) => {
  console.log("📱 Scan QR Code ini dengan WhatsApp di HP:\n");
  qrcode.generate(qr, { small: true });
  console.log("\n⏳ Menunggu scan...");
});

// Ready event
client.on("ready", () => {
  console.log("");
  console.log(
    "╔══════════════════════════════════════════════════════════════╗",
  );
  console.log(
    "║        ✅ BERHASIL TERKONEKSI KE WHATSAPP! ✅                 ║",
  );
  console.log(
    "╚══════════════════════════════════════════════════════════════╝",
  );
  console.log("");
  console.log("📱 Client Info:", client.info?.wid?._serialized || "Unknown");
  console.log("👤 Push Name:", client.info?.pushname || "Unknown");
  console.log("");
  console.log("✅ Session tersimpan di:", SESSION_PATH);
  console.log("");
  console.log("🚀 Bot siap digunakan!");
  console.log("");

  // Keep running for a bit to ensure session saves
  setTimeout(() => {
    console.log("✅ Session saved. Exiting...");
    process.exit(0);
  }, 5000);
});

// Authentication failure
client.on("auth_failure", (msg) => {
  console.error("❌ Auth failure:", msg);
  process.exit(1);
});

// Disconnected event
client.on("disconnected", (reason) => {
  console.log("❌ Disconnected:", reason);
  process.exit(1);
});

// Loading screen
client.on("loading_screen", (percent, message) => {
  console.log(`⏳ Loading: ${percent}% - ${message}`);
});

// Authenticated
client.on("authenticated", () => {
  console.log("✅ Authenticated!");
});

console.log("⏳ Initializing WhatsApp client...");
console.log("   (This may take a while on first run)");
console.log("");

// Initialize client
client.initialize().catch((err) => {
  console.error("❌ Failed to initialize:", err.message);
  process.exit(1);
});
