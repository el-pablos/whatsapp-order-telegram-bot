/**
 * Script untuk connect WhatsApp dengan QR code
 * Jalankan: node connect_wa.js
 */

const { WhatsAppClient } = require('./wa_client.js');
const qrcode = require('qrcode-terminal');

async function main() {
    console.log('╔══════════════════════════════════════════════════════╗');
    console.log('║     TAM STORE BOT - WhatsApp Connection Setup        ║');
    console.log('╚══════════════════════════════════════════════════════╝');
    console.log('');
    console.log('📱 Tunggu QR code muncul, lalu scan dengan WhatsApp...');
    console.log('');
    
    const client = new WhatsAppClient({
        sessionPath: './sessions/wa',
        qrCallback: (qr) => {
            console.log('\n🔲 SCAN QR CODE INI DENGAN WHATSAPP:\n');
            qrcode.generate(qr, { small: true });
            console.log('\n📱 Buka WhatsApp > Menu (⋮) > Linked Devices > Link a Device');
            console.log('');
        }
    });
    
    try {
        // Connect dengan QR code mode (usePairingCode = false)
        await client.connect(false);
        
        console.log('\n✅ WhatsApp connected successfully!');
        console.log('📱 Session tersimpan. Sekarang bisa jalankan via PM2.');
        console.log('');
        console.log('Jalankan: pm2 start tam-wa-bridge');
        
        // Keep alive for a bit to ensure session saved
        await new Promise(resolve => setTimeout(resolve, 5000));
        
        process.exit(0);
    } catch (error) {
        console.error('❌ Connection failed:', error.message);
        process.exit(1);
    }
}

main();
