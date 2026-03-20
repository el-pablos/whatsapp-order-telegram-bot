/**
 * WhatsApp Pairing Code Connection Script
 * Lebih stabil dari QR code
 */

const { default: makeWASocket, useMultiFileAuthState, DisconnectReason } = require('@whiskeysockets/baileys');
const pino = require('pino');
const fs = require('fs');
const readline = require('readline');

const SESSION_PATH = './sessions/wa';

// Get phone number from user
function askPhoneNumber() {
    return new Promise((resolve) => {
        const rl = readline.createInterface({
            input: process.stdin,
            output: process.stdout
        });
        
        console.log('');
        console.log('📱 Masukkan nomor WhatsApp yang akan diconnect');
        console.log('   Format: 628xxxxxxxxxx (tanpa + atau 0)');
        console.log('   Contoh: 6281234567890');
        console.log('');
        
        rl.question('Nomor HP: ', (answer) => {
            rl.close();
            // Clean phone number
            let phone = answer.replace(/[^0-9]/g, '');
            if (phone.startsWith('0')) {
                phone = '62' + phone.substring(1);
            }
            resolve(phone);
        });
    });
}

async function connectWhatsApp() {
    console.log('╔══════════════════════════════════════════════════════╗');
    console.log('║     TAM STORE BOT - WhatsApp Pairing Code Setup      ║');
    console.log('╚══════════════════════════════════════════════════════╝');
    
    // Ensure session directory exists
    if (!fs.existsSync(SESSION_PATH)) {
        fs.mkdirSync(SESSION_PATH, { recursive: true });
    }
    
    // Get phone number
    const phoneNumber = await askPhoneNumber();
    console.log(`\n📞 Menggunakan nomor: ${phoneNumber}\n`);
    
    // Load auth state
    const { state, saveCreds } = await useMultiFileAuthState(SESSION_PATH);
    
    // Create socket
    const sock = makeWASocket({
        auth: state,
        printQRInTerminal: false,
        logger: pino({ level: 'silent' }),
        browser: ['TAM Store Bot', 'Chrome', '120.0.0'],
    });
    
    // Request pairing code if not registered
    if (!sock.authState.creds.registered) {
        setTimeout(async () => {
            try {
                const code = await sock.requestPairingCode(phoneNumber);
                console.log('╔══════════════════════════════════════════════════════╗');
                console.log('║                                                      ║');
                console.log(`║     🔐 PAIRING CODE: ${code}                        ║`);
                console.log('║                                                      ║');
                console.log('╚══════════════════════════════════════════════════════╝');
                console.log('');
                console.log('📱 Cara memasukkan code:');
                console.log('   1. Buka WhatsApp di HP');
                console.log('   2. Tap Menu (⋮) atau Settings');
                console.log('   3. Pilih "Linked Devices"');
                console.log('   4. Tap "Link a Device"');
                console.log('   5. Pilih "Link with phone number instead"');
                console.log(`   6. Masukkan code: ${code}`);
                console.log('');
            } catch (err) {
                console.error('❌ Error requesting pairing code:', err.message);
            }
        }, 3000);
    }
    
    // Handle connection updates
    sock.ev.on('connection.update', async (update) => {
        const { connection, lastDisconnect } = update;
        
        if (connection === 'close') {
            const reason = lastDisconnect?.error?.output?.statusCode;
            
            if (reason === DisconnectReason.loggedOut) {
                console.log('❌ Logged out. Hapus folder sessions/wa dan coba lagi.');
                process.exit(1);
            } else if (reason !== 405) {
                console.log(`Reconnecting... (reason: ${reason})`);
                setTimeout(connectWhatsApp, 3000);
            }
        } else if (connection === 'open') {
            console.log('\n✅ BERHASIL TERKONEKSI KE WHATSAPP!');
            console.log('📱 Nomor:', sock.user?.id?.split(':')[0] || phoneNumber);
            console.log('👤 Nama:', sock.user?.name || 'Unknown');
            console.log('');
            console.log('Session tersimpan. Sekarang bisa start bot via PM2:');
            console.log('   pm2 start tam-wa-bridge');
            console.log('');
            
            // Exit after connection established
            setTimeout(() => process.exit(0), 5000);
        }
    });
    
    // Save credentials
    sock.ev.on('creds.update', saveCreds);
}

connectWhatsApp().catch(err => {
    console.error('Error:', err);
    process.exit(1);
});
