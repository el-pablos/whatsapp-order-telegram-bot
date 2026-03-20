/**
 * WhatsApp Pairing Code Connection - Baileys v7 ESM Version
 * Usage: node connect_wa_v7.mjs 628xxxxxxxxxx
 */

import makeWASocket, { useMultiFileAuthState, DisconnectReason } from '@whiskeysockets/baileys';
import pino from 'pino';
import fs from 'fs';
import { fileURLToPath } from 'url';
import { dirname, join } from 'path';

const __filename = fileURLToPath(import.meta.url);
const __dirname = dirname(__filename);

const SESSION_PATH = join(__dirname, 'sessions', 'wa');

// Get phone from argument
let phoneNumber = process.argv[2];

if (!phoneNumber) {
    console.log('');
    console.log('❌ ERROR: Masukkan nomor HP sebagai argument!');
    console.log('');
    console.log('Usage: node connect_wa_v7.mjs 628xxxxxxxxxx');
    console.log('Contoh: node connect_wa_v7.mjs 6281234567890');
    console.log('');
    process.exit(1);
}

// Clean phone number
phoneNumber = phoneNumber.replace(/[^0-9]/g, '');
if (phoneNumber.startsWith('0')) {
    phoneNumber = '62' + phoneNumber.substring(1);
}

async function connectWhatsApp() {
    console.log('╔══════════════════════════════════════════════════════════════╗');
    console.log('║     TAM STORE BOT - WhatsApp Pairing Code (Baileys v7)       ║');
    console.log('╚══════════════════════════════════════════════════════════════╝');
    console.log('');
    console.log(`📞 Nomor yang akan diconnect: ${phoneNumber}`);
    console.log('');

    // Ensure session directory exists
    if (!fs.existsSync(SESSION_PATH)) {
        fs.mkdirSync(SESSION_PATH, { recursive: true });
    }

    // Load auth state
    const { state, saveCreds } = await useMultiFileAuthState(SESSION_PATH);

    // Create socket - Baileys v7 compatible config
    const sock = makeWASocket({
        auth: state,
        printQRInTerminal: false,
        logger: pino({ level: 'warn' }),
        browser: ['TAM Store Bot', 'Chrome', '125.0.0'],
        syncFullHistory: false,
        markOnlineOnConnect: true,
    });

    let pairingCodeRequested = false;

    // Handle connection updates
    sock.ev.on('connection.update', async (update) => {
        const { connection, lastDisconnect, qr } = update;

        // Request pairing code when we're ready (after initial handshake)
        if (!sock.authState.creds.registered && !pairingCodeRequested && connection === undefined && !qr) {
            pairingCodeRequested = true;
            setTimeout(async () => {
                try {
                    console.log('⏳ Requesting pairing code...\n');
                    const code = await sock.requestPairingCode(phoneNumber);
                    console.log('╔══════════════════════════════════════════════════════════════╗');
                    console.log('║                                                              ║');
                    console.log(`║           🔐 PAIRING CODE:  ${code}                         ║`);
                    console.log('║                                                              ║');
                    console.log('╚══════════════════════════════════════════════════════════════╝');
                    console.log('');
                    console.log('📱 CARA PAIRING:');
                    console.log('   1. Buka WhatsApp di HP');
                    console.log('   2. Tap Menu (⋮) atau Settings');
                    console.log('   3. Pilih "Linked Devices"');
                    console.log('   4. Tap "Link a Device"');
                    console.log('   5. TAP "Link with phone number instead"');
                    console.log(`   6. Masukkan code: ${code}`);
                    console.log('');
                    console.log('⏳ Menunggu kamu masukkan code di WhatsApp...');
                    console.log('   (Timeout dalam 60 detik)');
                    console.log('');
                } catch (err) {
                    console.error('❌ Error requesting pairing code:', err.message);
                    if (err.message.includes('rate') || err.message.includes('limit')) {
                        console.log('⚠️  Rate limited. Tunggu 5-10 menit dan coba lagi.');
                    }
                    if (err.message.includes('Connection Closed')) {
                        console.log('⚠️  Connection closed. Pastikan VPS punya akses ke WhatsApp servers.');
                    }
                    process.exit(1);
                }
            }, 3000);
        }

        if (connection === 'close') {
            const reason = lastDisconnect?.error?.output?.statusCode;
            console.log(`Connection closed (reason: ${reason})`);

            if (reason === DisconnectReason.loggedOut) {
                console.log('❌ Logged out!');
                process.exit(1);
            } else if (reason === 405) {
                // Method not allowed - might be rate limited or blocked
                console.log('⚠️  Error 405 - Method Not Allowed');
                console.log('   Kemungkinan penyebab:');
                console.log('   - Rate limited (coba lagi dalam 5-10 menit)');
                console.log('   - IP blocked (coba pakai VPN/proxy)');
                console.log('   - WhatsApp server issue (coba lagi nanti)');
                process.exit(1);
            } else if (reason === 408 || reason === 515) {
                console.log('⏳ Reconnecting in 5s...');
                setTimeout(connectWhatsApp, 5000);
            } else if (!pairingCodeRequested) {
                // Initial connection might fail, retry
                console.log('⏳ Retrying connection...');
                setTimeout(connectWhatsApp, 3000);
            }
        } else if (connection === 'open') {
            console.log('');
            console.log('╔══════════════════════════════════════════════════════════════╗');
            console.log('║        ✅ BERHASIL TERKONEKSI KE WHATSAPP! ✅                 ║');
            console.log('╚══════════════════════════════════════════════════════════════╝');
            console.log('');
            console.log('📱 Nomor:', sock.user?.id?.split(':')[0] || phoneNumber);
            console.log('👤 Nama:', sock.user?.name || 'Unknown');
            console.log('');
            console.log('✅ Session tersimpan di:', SESSION_PATH);
            console.log('');
            console.log('🚀 Sekarang start bot dengan PM2:');
            console.log('   pm2 restart tam-wa-bridge');
            console.log('   pm2 save');
            console.log('');

            // Wait then exit
            setTimeout(() => process.exit(0), 3000);
        }
    });

    // Save credentials
    sock.ev.on('creds.update', saveCreds);
}

connectWhatsApp().catch(err => {
    console.error('❌ Fatal Error:', err.message);
    console.error(err.stack);
    process.exit(1);
});
