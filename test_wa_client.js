/**
 * Example usage of WhatsApp Client
 * Run this to test the WhatsApp connection
 */

const { WhatsAppClient, promptPairingMode, promptPhoneNumber } = require('./wa_client');

async function main() {
    console.log('🌀 TAMA AI WhatsApp Client Test\n');

    // Ask user for pairing mode
    const usePairingCode = await promptPairingMode();
    let phoneNumber = null;

    if (usePairingCode) {
        phoneNumber = await promptPhoneNumber();
    }

    // Initialize WhatsApp client
    const wa = new WhatsAppClient({
        sessionDir: './wa_sessions',
        
        // QR callback (only triggered if using QR mode)
        qrCallback: (qr) => {
            console.log('QR Code:', qr);
            console.log('\nScan this QR code with WhatsApp app');
            console.log('WhatsApp > Settings > Linked Devices > Link a Device\n');
        },
        
        // Message callback
        messageCallback: async (msg) => {
            console.log('\n📩 New Message:');
            console.log('From:', msg.from);
            console.log('Sender:', msg.sender);
            console.log('Text:', msg.text);
            console.log('Type:', msg.type);
            console.log('Is Group:', msg.isGroup);
            
            // Auto-reply example
            if (msg.text.toLowerCase().includes('ping')) {
                await wa.reply(msg, 'pong! 🏓');
            } else if (msg.text.toLowerCase().includes('halo')) {
                await wa.reply(msg, 'halo juga! gw tama ai bot 🌀');
            }
        },
        
        // Connected callback
        connectedCallback: () => {
            console.log('\n✅ Bot is ready!');
            console.log('Self JID:', wa.getSelfJid());
            console.log('Waiting for messages...\n');
        },
        
        // Disconnected callback
        disconnectedCallback: (reason) => {
            console.log('\n❌ Disconnected. Reason:', reason);
        },
    });

    try {
        // Connect
        await wa.connect(usePairingCode, phoneNumber);

        // Keep process alive
        console.log('✅ Client initialized. Press Ctrl+C to exit.\n');
        
        // Example: Send a test message after 5 seconds (disabled by default)
        // setTimeout(async () => {
        //     const testNumber = '628xxx'; // Replace with actual number
        //     const jid = wa.formatJid(testNumber);
        //     await wa.sendMessage(jid, 'test message dari bot 🌀');
        // }, 5000);

    } catch (error) {
        console.error('Failed to connect:', error);
        process.exit(1);
    }

    // Graceful shutdown
    process.on('SIGINT', async () => {
        console.log('\n\n👋 Shutting down...');
        await wa.disconnect();
        process.exit(0);
    });
}

main().catch(console.error);
