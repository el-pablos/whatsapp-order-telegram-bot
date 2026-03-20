/**
 * WhatsApp Auto Pairing Code - pass phone number as argument
 * Usage: node connect_wa_auto.js 628xxxxxxxxxx
 */

const { default: makeWASocket, useMultiFileAuthState, DisconnectReason } = require('@whiskeysockets/baileys');
const pino = require('pino');
const fs = require('fs');

const SESSION_PATH = './sessions/wa';

// Get phone from argument
let phoneNumber = process.argv[2];

if (!phoneNumber) {
    console.log('');
    console.log('❌ ERROR: Masukkan nomor HP sebagai argument!');
    console.log('');
    console.log('Usage: node connect_wa_auto.js 628xxxxxxxxxx');
    console.log('Contoh: node connect_wa_auto.js 6281234567890');
    console.log('');
    process.exit(1);
}

// Clean phone number
phoneNumber = phoneNumber.replace(/[^0-9]/g, '');
if (phoneNumber.startsWith('0')) {
    phoneNumber = '62' + phoneNumber.substring(1);
}

async function connectWhatsApp() {
    console.log('╔══════════════════════════════════════════════════════╗');
    console.log('║     TAM STORE BOT - WhatsApp Pairing Code Setup      ║');
    console.log('╚══════════════════════════════════════════════════════╝');
    console.log('');
    console.log(`📞 Nomor yang akan diconnect: ${phoneNumber}`);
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
        printQRInTerminal: false,
        logger: pino({ level: 'warn' }),
        browser: ['TAM Store Bot', 'Chrome', '120.0.0'],
    });
    
    let pairingCodeRequested = false;
    
    // Request pairing code if not registered
    if (!sock.authState.creds.registered && !pairingCodeRequested) {
        pairingCodeRequested = true;
        setTimeout(async () => {
            try {
                console.log('⏳ Requesting pairing code...\n');
                const code = await sock.requestPairingCode(phoneNumber);
                console.log('╔══════════════════════════════════════════════════════╗');
                console.log('║                                                      ║');
                console.log(`║         🔐 PAIRING CODE:  ${code}                   ║`);
                console.log('║                                                      ║');
                console.log('╚══════════════════════════════════════════════════════╝');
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
                console.log('');
            } catch (err) {
                console.error('❌ Error:', err.message);
                if (err.message.includes('rate')) {
                    console.log('⚠️  Terlalu banyak request. Tunggu 5-10 menit.');
                }
                process.exit(1);
            }
        }, 2000);
    }
    
    // Handle connection updates
    sock.ev.on('connection.update', async (update) => {
        const { connection, lastDisconnect } = update;
        
        if (connection === 'close') {
            const reason = lastDisconnect?.error?.output?.statusCode;
            console.log(`Connection closed (reason: ${reason})`);
            
            if (reason === DisconnectReason.loggedOut) {
                console.log('❌ Logged out!');
                process.exit(1);
            } else if (reason === 408 || reason === 515) {
                console.log('⏳ Reconnecting in 5s...');
                setTimeout(connectWhatsApp, 5000);
            }
        } else if (connection === 'open') {
            console.log('');
            console.log('╔══════════════════════════════════════════════════════╗');
            console.log('║      ✅ BERHASIL TERKONEKSI KE WHATSAPP! ✅          ║');
            console.log('╚══════════════════════════════════════════════════════╝');
            console.log('');
            console.log('📱 Nomor:', sock.user?.id?.split(':')[0] || phoneNumber);
            console.log('👤 Nama:', sock.user?.name || 'Unknown');
            console.log('');
            console.log('✅ Session tersimpan di:', SESSION_PATH);
            console.log('');
            console.log('🚀 Sekarang start bot dengan PM2:');
            console.log('   pm2 start tam-wa-bridge');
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
    console.error('❌ Error:', err.message);
    process.exit(1);
});
