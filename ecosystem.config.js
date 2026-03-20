/**
 * PM2 Ecosystem Configuration for TAM STORE BOT
 *
 * Usage:
 *   pm2 start ecosystem.config.js
 *   pm2 stop all
 *   pm2 restart all
 *   pm2 logs
 *   pm2 status
 */

module.exports = {
  apps: [
    {
      name: "tam-wa-bridge",
      script: "wa_client.js",
      interpreter: "node",
      cwd: "/root/.openclaw/workspace/whatsapp-order-telegram-bot",
      instances: 1,
      autorestart: true,
      watch: false,
      max_memory_restart: "512M",
      env: {
        NODE_ENV: "production",
        PORT: 3001,
      },
      error_file: "./logs/wa-bridge-error.log",
      out_file: "./logs/wa-bridge-out.log",
      log_date_format: "YYYY-MM-DD HH:mm:ss Z",
      merge_logs: true,
      kill_timeout: 5000,
      wait_ready: true,
      listen_timeout: 10000,
    },
    {
      name: "tam-bot",
      script: "main.py",
      interpreter: "python3",
      cwd: "/root/.openclaw/workspace/whatsapp-order-telegram-bot",
      instances: 1,
      autorestart: true,
      watch: false,
      max_memory_restart: "768M",
      env: {
        PYTHONUNBUFFERED: "1",
        ENVIRONMENT: "production",
      },
      error_file: "./logs/bot-error.log",
      out_file: "./logs/bot-out.log",
      log_date_format: "YYYY-MM-DD HH:mm:ss Z",
      merge_logs: true,
      kill_timeout: 5000,
      wait_ready: false,
      // Start after wa-bridge is ready
      wait_ready: true,
      listen_timeout: 15000,
    },
  ],

  deploy: {
    production: {
      user: "root",
      host: "localhost",
      ref: "origin/main",
      repo: "https://github.com/el-pablos/whatsapp-order-telegram-bot.git",
      path: "/root/.openclaw/workspace/whatsapp-order-telegram-bot",
      "post-deploy":
        "npm install && pm2 reload ecosystem.config.js --env production",
    },
  },
};
