/**
 * WhatsApp QR Code Connection - Baileys 6.x
 * Simple QR code based authentication
 */

const {
  default: makeWASocket,
  useMultiFileAuthState,
  DisconnectReason,
} = require("@whiskeysockets/baileys");
const pino = require("pino");
const fs = require("fs");
const qrcode = require("qrcode-terminal");

const SESSION_PATH = "./sessions/wa";

async function connectWhatsApp() {
  console.log(
    "╔══════════════════════════════════════════════════════════════╗",
  );
  console.log(
    "║          TAM STORE BOT - WhatsApp QR Code Setup              ║",
  );
  console.log(
    "╚══════════════════════════════════════════════════════════════╝",
  );
  console.log("");

  // Ensure session directory exists
  if (!fs.existsSync(SESSION_PATH)) {
    fs.mkdirSync(SESSION_PATH, { recursive: true });
  }

  // Load auth state
  const { state, saveCreds } = await useMultiFileAuthState(SESSION_PATH);

  // Create socket
  const sock = makeWASocket({
    auth: state,
    printQRInTerminal: true, // Will print QR to terminal
    logger: pino({ level: "silent" }),
    browser: ["TAM Store Bot", "Chrome", "120.0.0"],
  });

  // Handle connection updates
  sock.ev.on("connection.update", async (update) => {
    const { connection, lastDisconnect, qr } = update;

    if (qr) {
      console.log("\n📱 Scan QR code dengan WhatsApp di HP kamu!\n");
      // QR will be printed by printQRInTerminal: true
    }

    if (connection === "close") {
      const reason = lastDisconnect?.error?.output?.statusCode;
      console.log(`Connection closed (reason: ${reason})`);

      if (reason === DisconnectReason.loggedOut) {
        console.log("❌ Logged out!");
        process.exit(1);
      } else {
        console.log("⏳ Reconnecting in 3s...");
        setTimeout(connectWhatsApp, 3000);
      }
    } else if (connection === "open") {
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
      console.log("📱 Nomor:", sock.user?.id?.split(":")[0] || "Unknown");
      console.log("👤 Nama:", sock.user?.name || "Unknown");
      console.log("");
      console.log("✅ Session tersimpan di:", SESSION_PATH);
      console.log("");
      console.log("🚀 Sekarang start bot dengan PM2:");
      console.log("   pm2 restart tam-wa-bridge");
      console.log("   pm2 save");
      console.log("");

      // Wait then exit
      setTimeout(() => process.exit(0), 3000);
    }
  });

  // Save credentials
  sock.ev.on("creds.update", saveCreds);
}

connectWhatsApp().catch((err) => {
  console.error("❌ Fatal Error:", err.message);
  console.error(err.stack);
  process.exit(1);
});
