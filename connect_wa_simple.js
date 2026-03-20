/**
 * Simple WhatsApp QR Code Connection Script
 */

const { default: makeWASocket, useMultiFileAuthState, DisconnectReason } = require('@whiskeysockets/baileys');
const qrcode = require('qrcode-terminal');
const pino = require('pino');
const fs = require('fs');
const path = require('path');

const SESSION_PATH = './sessions/wa';

async function connectWhatsApp() {
    console.log('╔══════════════════════════════════════════════════════╗');
    console.log('║     TAM STORE BOT - WhatsApp Connection Setup        ║');
    console.log('╚══════════════════════════════════════════════════════╝');
    console.log('');
    
    // Ensure session directory exists
    if (!fs.existsSync(SESSION_PATH)) {
        fs.mkdirSync(SESSION_PATH, { recursive: true });
    }
    
    // Load auth state
    const { state, saveCreds } = await useMultiFileAuthState(SESSION_PATH);
    
    // Create socket
    const sock = makeWASocket({
        auth: state,
        printQRInTerminal: false, // We'll handle QR ourselves
        logger: pino({ level: 'silent' }),
        browser: ['TAM Store Bot', 'Chrome', '120.0.0'],
    });
    
    // Handle connection updates
    sock.ev.on('connection.update', async (update) => {
        const { connection, lastDisconnect, qr } = update;
        
        if (qr) {
            console.log('\n🔲 SCAN QR CODE INI DENGAN WHATSAPP:\n');
            qrcode.generate(qr, { small: true });
            console.log('\n📱 Cara scan:');
            console.log('   1. Buka WhatsApp di HP');
            console.log('   2. Tap Menu (⋮) atau Settings');
            console.log('   3. Pilih "Linked Devices"');
            console.log('   4. Tap "Link a Device"');
            console.log('   5. Scan QR code di atas');
            console.log('');
        }
        
        if (connection === 'close') {
            const reason = lastDisconnect?.error?.output?.statusCode;
            console.log('Connection closed, reason:', reason);
            
            if (reason !== DisconnectReason.loggedOut) {
                console.log('Reconnecting...');
                connectWhatsApp();
            } else {
                console.log('Logged out. Please delete session and try again.');
            }
        } else if (connection === 'open') {
            console.log('\n✅ BERHASIL TERKONEKSI KE WHATSAPP!');
            console.log('📱 Nomor:', sock.user?.id?.split(':')[0] || 'Unknown');
            console.log('👤 Nama:', sock.user?.name || 'Unknown');
            console.log('');
            console.log('Session tersimpan di:', path.resolve(SESSION_PATH));
            console.log('');
            console.log('🚀 Sekarang kamu bisa start bot via PM2:');
            console.log('   pm2 start tam-wa-bridge');
            console.log('');
            
            // Wait a bit then exit
            setTimeout(() => {
                console.log('Exiting in 3 seconds...');
                setTimeout(() => process.exit(0), 3000);
            }, 2000);
        }
    });
    
    // Save credentials
    sock.ev.on('creds.update', saveCreds);
    
    console.log('📱 Menunggu QR code...\n');
}

connectWhatsApp().catch(err => {
    console.error('Error:', err);
    process.exit(1);
});
