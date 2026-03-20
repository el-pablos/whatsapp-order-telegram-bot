/**
 * WhatsApp Client Module - Baileys-based
 * Supports pairing code AND QR code authentication
 * Session persistence, event handlers, message sending
 * REST API bridge for Python integration
 */

const {
  default: makeWASocket,
  DisconnectReason,
  useMultiFileAuthState,
  makeInMemoryStore,
  makeCacheableSignalKeyStore,
} = require("@whiskeysockets/baileys");
const { Boom } = require("@hapi/boom");
const P = require("pino");
const readline = require("readline");
const fs = require("fs");
const path = require("path");
const http = require("http");
const https = require("https");
const express = require("express");
const bodyParser = require("body-parser");

// Webhook configuration for Python backend
const PYTHON_WEBHOOK_URL =
  process.env.PYTHON_WEBHOOK_URL || "http://127.0.0.1:8766/webhook/message";
const WEBHOOK_TIMEOUT = parseInt(process.env.WEBHOOK_TIMEOUT) || 5000;

/**
 * Send webhook to Python backend
 * @param {object} data - Message data to send
 * @returns {Promise<boolean>} - Whether webhook was sent successfully
 */
async function sendWebhookToPython(data) {
  return new Promise((resolve) => {
    try {
      const url = new URL(PYTHON_WEBHOOK_URL);
      const isHttps = url.protocol === "https:";
      const client = isHttps ? https : http;

      const payload = JSON.stringify(data);

      const options = {
        hostname: url.hostname,
        port: url.port || (isHttps ? 443 : 80),
        path: url.pathname,
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "Content-Length": Buffer.byteLength(payload),
          "X-Webhook-Source": "wa-client-nodejs",
        },
        timeout: WEBHOOK_TIMEOUT,
      };

      const req = client.request(options, (res) => {
        let responseData = "";
        res.on("data", (chunk) => {
          responseData += chunk;
        });
        res.on("end", () => {
          if (res.statusCode >= 200 && res.statusCode < 300) {
            console.log(`✅ Webhook sent successfully: ${res.statusCode}`);
            resolve(true);
          } else {
            console.error(`⚠️ Webhook failed with status: ${res.statusCode}`);
            resolve(false);
          }
        });
      });

      req.on("error", (error) => {
        console.error(`❌ Webhook error: ${error.message}`);
        resolve(false);
      });

      req.on("timeout", () => {
        console.error(`❌ Webhook timeout after ${WEBHOOK_TIMEOUT}ms`);
        req.destroy();
        resolve(false);
      });

      req.write(payload);
      req.end();
    } catch (error) {
      console.error(`❌ Webhook exception: ${error.message}`);
      resolve(false);
    }
  });
}

class WhatsAppClient {
  constructor(options = {}) {
    this.sessionDir = options.sessionDir || path.join(__dirname, "wa_sessions");
    this.qrCallback = options.qrCallback || null;
    this.messageCallback = options.messageCallback || null;
    this.connectedCallback = options.connectedCallback || null;
    this.disconnectedCallback = options.disconnectedCallback || null;
    this.logger = options.logger || P({ level: "silent" });
    this.sock = null;
    this.store = null;
    this.state = null;
    this.saveCreds = null;
    this.isConnected = false;
    this.reconnectAttempts = 0;
    this.maxReconnectAttempts = 10;
    this.usePairingCode = false;
    this.phoneNumber = null;
  }

  /**
   * Initialize WhatsApp client with pairing mode selection
   * @param {boolean} usePairingCode - true for pairing code, false for QR
   * @param {string} phoneNumber - Required if usePairingCode is true (format: 628xxx)
   */
  async connect(usePairingCode = false, phoneNumber = null) {
    this.usePairingCode = usePairingCode;
    this.phoneNumber = phoneNumber;

    // Ensure session directory exists
    if (!fs.existsSync(this.sessionDir)) {
      fs.mkdirSync(this.sessionDir, { recursive: true });
    }

    // Load auth state
    const { state, saveCreds } = await useMultiFileAuthState(this.sessionDir);
    this.state = state;
    this.saveCreds = saveCreds;

    // Initialize message store
    this.store = makeInMemoryStore({ logger: this.logger });
    this.store.readFromFile(path.join(this.sessionDir, "store.json"));

    // Save store every 10 seconds
    setInterval(() => {
      this.store.writeToFile(path.join(this.sessionDir, "store.json"));
    }, 10_000);

    await this._startSocket();
  }

  async _startSocket() {
    const { state, saveCreds } = this;

    this.sock = makeWASocket({
      logger: this.logger,
      printQRInTerminal: !this.usePairingCode, // Show QR in terminal if not using pairing code
      auth: {
        creds: state.creds,
        keys: makeCacheableSignalKeyStore(state.keys, this.logger),
      },
      browser: ["OpenClaw WhatsApp Bot", "Chrome", "122.0.0"],
      generateHighQualityLinkPreview: true,
    });

    this.store?.bind(this.sock.ev);

    // Handle pairing code flow
    if (this.usePairingCode && !this.sock.authState.creds.registered) {
      if (!this.phoneNumber) {
        throw new Error("Phone number required for pairing code method");
      }

      // Request pairing code
      const code = await this.sock.requestPairingCode(this.phoneNumber);
      console.log(`\n🔐 PAIRING CODE: ${code}`);
      console.log(
        `Enter this code in WhatsApp: Settings > Linked Devices > Link a Device`,
      );
      console.log(`Code format: ${code.match(/.{1,4}/g).join("-")}\n`);
    }

    // Connection update handler
    this.sock.ev.on("connection.update", async (update) => {
      const { connection, lastDisconnect, qr } = update;

      // QR code received (only if not using pairing code)
      if (qr && !this.usePairingCode) {
        console.log("\n📱 QR Code received - scan with WhatsApp app:\n");
        if (this.qrCallback) {
          this.qrCallback(qr);
        }
      }

      // Connection state changes
      if (connection === "close") {
        this.isConnected = false;

        const shouldReconnect =
          lastDisconnect?.error instanceof Boom
            ? lastDisconnect.error.output.statusCode !==
              DisconnectReason.loggedOut
            : true;

        const reason =
          lastDisconnect?.error instanceof Boom
            ? lastDisconnect.error.output.statusCode
            : "unknown";

        console.log(`❌ Connection closed. Reason: ${reason}`);

        if (this.disconnectedCallback) {
          this.disconnectedCallback(reason);
        }

        if (
          shouldReconnect &&
          this.reconnectAttempts < this.maxReconnectAttempts
        ) {
          this.reconnectAttempts++;
          console.log(
            `🔄 Reconnecting... (attempt ${this.reconnectAttempts}/${this.maxReconnectAttempts})`,
          );
          setTimeout(() => this._startSocket(), 3000);
        } else if (this.reconnectAttempts >= this.maxReconnectAttempts) {
          console.log(
            "❌ Max reconnect attempts reached. Please restart manually.",
          );
        } else {
          console.log("❌ Logged out. Please authenticate again.");
        }
      } else if (connection === "open") {
        this.isConnected = true;
        this.reconnectAttempts = 0;
        console.log("✅ WhatsApp connected successfully!");

        if (this.connectedCallback) {
          this.connectedCallback();
        }
      }
    });

    // Save credentials on update
    this.sock.ev.on("creds.update", saveCreds);

    // Message handler
    this.sock.ev.on("messages.upsert", async ({ messages, type }) => {
      if (type !== "notify") return;

      for (const msg of messages) {
        // Ignore messages from self
        if (msg.key.fromMe) continue;

        // Extract message info
        const from = msg.key.remoteJid;
        const isGroup = from.endsWith("@g.us");
        const sender = isGroup ? msg.key.participant : from;

        let messageText = "";
        let messageType = "text";
        let mediaData = null;

        // Extract message content
        if (msg.message?.conversation) {
          messageText = msg.message.conversation;
        } else if (msg.message?.extendedTextMessage?.text) {
          messageText = msg.message.extendedTextMessage.text;
        } else if (msg.message?.imageMessage) {
          messageType = "image";
          messageText = msg.message.imageMessage.caption || "";
        } else if (msg.message?.videoMessage) {
          messageType = "video";
          messageText = msg.message.videoMessage.caption || "";
        } else if (msg.message?.documentMessage) {
          messageType = "document";
          messageText = msg.message.documentMessage.caption || "";
        }

        const messageData = {
          id: msg.key.id,
          from,
          sender,
          isGroup,
          text: messageText,
          type: messageType,
          timestamp: msg.messageTimestamp,
          message: msg,
        };

        console.log(`📨 Message from ${sender}: ${messageText}`);

        // Send webhook to Python backend (non-blocking)
        const webhookPayload = {
          id: msg.key.id,
          sender: sender,
          message: messageText,
          message_type: messageType,
          is_group: isGroup,
          from: from,
          timestamp:
            parseInt(msg.messageTimestamp) || Math.floor(Date.now() / 1000),
        };
        sendWebhookToPython(webhookPayload).catch((err) => {
          console.error("Webhook send error:", err);
        });

        // Call message callback
        if (this.messageCallback) {
          try {
            await this.messageCallback(messageData);
          } catch (error) {
            console.error("Error in message callback:", error);
          }
        }
      }
    });
  }

  /**
   * Send text message
   * @param {string} to - Recipient JID (e.g., '628xxx@s.whatsapp.net' or 'groupid@g.us')
   * @param {string} text - Message text
   * @param {object} options - Additional options (quoted message, etc.)
   */
  async sendMessage(to, text, options = {}) {
    if (!this.isConnected || !this.sock) {
      throw new Error("WhatsApp not connected");
    }

    const message = { text };

    // Add quoted message if provided
    if (options.quoted) {
      message.quoted = options.quoted;
    }

    try {
      const sent = await this.sock.sendMessage(to, message);
      console.log(`✅ Message sent to ${to}`);
      return sent;
    } catch (error) {
      console.error("Failed to send message:", error);
      throw error;
    }
  }

  /**
   * Send image with optional caption
   * @param {string} to - Recipient JID
   * @param {Buffer|string} image - Image buffer or file path
   * @param {string} caption - Image caption
   */
  async sendImage(to, image, caption = "") {
    if (!this.isConnected || !this.sock) {
      throw new Error("WhatsApp not connected");
    }

    let imageBuffer;
    if (typeof image === "string") {
      imageBuffer = fs.readFileSync(image);
    } else {
      imageBuffer = image;
    }

    try {
      const sent = await this.sock.sendMessage(to, {
        image: imageBuffer,
        caption,
      });
      console.log(`✅ Image sent to ${to}`);
      return sent;
    } catch (error) {
      console.error("Failed to send image:", error);
      throw error;
    }
  }

  /**
   * Reply to a message
   * @param {object} messageData - Original message data from messageCallback
   * @param {string} text - Reply text
   */
  async reply(messageData, text) {
    return await this.sendMessage(messageData.from, text, {
      quoted: messageData.message,
    });
  }

  /**
   * Get self JID (own WhatsApp number)
   */
  getSelfJid() {
    return this.sock?.user?.id || null;
  }

  /**
   * Format phone number to JID
   * @param {string} phoneNumber - Phone number (e.g., '628xxx')
   */
  formatJid(phoneNumber) {
    // Remove non-digits
    const cleaned = phoneNumber.replace(/\D/g, "");
    return `${cleaned}@s.whatsapp.net`;
  }

  /**
   * Check if connected
   */
  isOnline() {
    return this.isConnected && this.sock !== null;
  }

  /**
   * Disconnect and cleanup
   */
  async disconnect() {
    if (this.sock) {
      await this.sock.logout();
      this.sock = null;
    }
    this.isConnected = false;
    console.log("👋 WhatsApp disconnected");
  }
}

// Helper function for interactive mode
async function promptPairingMode() {
  const rl = readline.createInterface({
    input: process.stdin,
    output: process.stdout,
  });

  return new Promise((resolve) => {
    rl.question(
      "Choose authentication method:\n1. QR Code\n2. Pairing Code\nEnter choice (1 or 2): ",
      (answer) => {
        rl.close();
        resolve(answer.trim() === "2");
      },
    );
  });
}

async function promptPhoneNumber() {
  const rl = readline.createInterface({
    input: process.stdin,
    output: process.stdout,
  });

  return new Promise((resolve) => {
    rl.question(
      "Enter your WhatsApp phone number (format: 628xxx): ",
      (answer) => {
        rl.close();
        resolve(answer.trim());
      },
    );
  });
}

// ========================================
// REST API Bridge for Python Integration
// ========================================

const app = express();
app.use(bodyParser.json());

const API_PORT = process.env.WA_API_PORT || 3001;

// Global client instance for API access
let waClientInstance = null;

/**
 * Set the WhatsApp client instance for API endpoints
 * @param {WhatsAppClient} client - WhatsApp client instance
 */
function setApiClient(client) {
  waClientInstance = client;
}

/**
 * GET /health - Check connection status
 * Response: { success, connected, message }
 */
app.get("/health", (req, res) => {
  const connected = waClientInstance?.isOnline() || false;
  res.json({
    success: true,
    connected,
    message: connected ? "WhatsApp terhubung" : "WhatsApp tidak terhubung",
  });
});

/**
 * GET /status - Get detailed connection status
 * Response: { success, data: { connected, selfJid, reconnectAttempts } }
 */
app.get("/status", (req, res) => {
  const connected = waClientInstance?.isOnline() || false;
  const selfJid = waClientInstance?.getSelfJid() || null;
  const reconnectAttempts = waClientInstance?.reconnectAttempts || 0;

  res.json({
    success: true,
    message: "Status berhasil diambil",
    data: {
      connected,
      selfJid,
      reconnectAttempts,
      maxReconnectAttempts: waClientInstance?.maxReconnectAttempts || 10,
    },
  });
});

/**
 * POST /send - Send text message
 * Body: { to: string, message: string }
 * Response: { success, message, data }
 */
app.post("/send", async (req, res) => {
  try {
    const { to, message } = req.body;

    // Validation
    if (!to || !message) {
      return res.status(422).json({
        success: false,
        message: "Validasi gagal",
        errors: {
          to: !to ? ["Field 'to' wajib diisi"] : [],
          message: !message ? ["Field 'message' wajib diisi"] : [],
        },
        code: "VALIDATION_ERROR",
      });
    }

    if (!waClientInstance?.isOnline()) {
      return res.status(503).json({
        success: false,
        message: "WhatsApp tidak terhubung",
        code: "SERVICE_UNAVAILABLE",
      });
    }

    // Format JID if needed (support raw number input)
    const jid = to.includes("@") ? to : waClientInstance.formatJid(to);

    const result = await waClientInstance.sendMessage(jid, message);

    res.json({
      success: true,
      message: "Pesan berhasil dikirim",
      data: {
        to: jid,
        messageId: result?.key?.id || null,
      },
    });
  } catch (error) {
    console.error("API /send error:", error);
    res.status(500).json({
      success: false,
      message: error.message || "Gagal mengirim pesan",
      code: "INTERNAL_SERVER_ERROR",
    });
  }
});

/**
 * POST /send-image - Send image with caption
 * Body: { to: string, image_path: string, caption?: string }
 * Response: { success, message, data }
 */
app.post("/send-image", async (req, res) => {
  try {
    const { to, image_path, caption = "" } = req.body;

    // Validation
    if (!to || !image_path) {
      return res.status(422).json({
        success: false,
        message: "Validasi gagal",
        errors: {
          to: !to ? ["Field 'to' wajib diisi"] : [],
          image_path: !image_path ? ["Field 'image_path' wajib diisi"] : [],
        },
        code: "VALIDATION_ERROR",
      });
    }

    // Check if file exists
    if (!fs.existsSync(image_path)) {
      return res.status(400).json({
        success: false,
        message: "File gambar tidak ditemukan",
        errors: {
          image_path: [`File tidak ditemukan: ${image_path}`],
        },
        code: "FILE_NOT_FOUND",
      });
    }

    if (!waClientInstance?.isOnline()) {
      return res.status(503).json({
        success: false,
        message: "WhatsApp tidak terhubung",
        code: "SERVICE_UNAVAILABLE",
      });
    }

    // Format JID if needed
    const jid = to.includes("@") ? to : waClientInstance.formatJid(to);

    const result = await waClientInstance.sendImage(jid, image_path, caption);

    res.json({
      success: true,
      message: "Gambar berhasil dikirim",
      data: {
        to: jid,
        messageId: result?.key?.id || null,
      },
    });
  } catch (error) {
    console.error("API /send-image error:", error);
    res.status(500).json({
      success: false,
      message: error.message || "Gagal mengirim gambar",
      code: "INTERNAL_SERVER_ERROR",
    });
  }
});

/**
 * Start the REST API server
 * @param {WhatsAppClient} client - WhatsApp client instance to use
 */
function startApiServer(client) {
  setApiClient(client);

  app.listen(API_PORT, () => {
    console.log(`WhatsApp Bridge API running on port ${API_PORT}`);
  });
}

module.exports = {
  WhatsAppClient,
  promptPairingMode,
  promptPhoneNumber,
  sendWebhookToPython,
  setApiClient,
  startApiServer,
  app, // Export for testing
};
