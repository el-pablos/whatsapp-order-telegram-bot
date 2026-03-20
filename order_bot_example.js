/**
 * Advanced Example: WhatsApp Client for Order Management
 * Demonstrates full integration with order processing
 */

const { WhatsAppClient } = require('./wa_client');
const fs = require('fs');
const path = require('path');

// Simulated order database (in production, use PostgreSQL/MongoDB)
const orders = new Map();

// Order status enum
const OrderStatus = {
    PENDING: 'pending',
    AWAITING_PAYMENT: 'awaiting_payment',
    PAID: 'paid',
    PROCESSING: 'processing',
    DELIVERED: 'delivered',
    CANCELLED: 'cancelled',
};

/**
 * Parse order from message text
 * Format: "pesan [item] [qty] [nama] [alamat]"
 * Example: "pesan nasi goreng 2 Tama Jakarta Selatan"
 */
function parseOrder(text) {
    const parts = text.toLowerCase().split(' ');
    
    if (parts[0] !== 'pesan' || parts.length < 5) {
        return null;
    }
    
    const item = parts.slice(1, -3).join(' ');
    const qty = parseInt(parts[parts.length - 3]) || 1;
    const name = parts[parts.length - 2];
    const address = parts[parts.length - 1];
    
    return {
        item,
        qty,
        name,
        address,
        price: 25000, // Fixed price example
        total: 25000 * qty,
    };
}

/**
 * Generate order ID
 */
function generateOrderId() {
    const timestamp = Date.now().toString(36);
    const random = Math.random().toString(36).substring(2, 7);
    return `ORD-${timestamp}-${random}`.toUpperCase();
}

/**
 * Save order to database
 */
function saveOrder(orderId, orderData, customerJid) {
    orders.set(orderId, {
        id: orderId,
        customer: customerJid,
        status: OrderStatus.PENDING,
        createdAt: new Date(),
        ...orderData,
    });
    
    console.log(`💾 Order saved: ${orderId}`);
    return orders.get(orderId);
}

/**
 * Update order status
 */
function updateOrderStatus(orderId, status) {
    const order = orders.get(orderId);
    if (order) {
        order.status = status;
        order.updatedAt = new Date();
        console.log(`🔄 Order ${orderId} status: ${status}`);
        return order;
    }
    return null;
}

/**
 * Get customer orders
 */
function getCustomerOrders(customerJid) {
    return Array.from(orders.values())
        .filter(order => order.customer === customerJid)
        .sort((a, b) => b.createdAt - a.createdAt);
}

/**
 * Format order details for WhatsApp message
 */
function formatOrderDetails(order) {
    return `
📦 *ORDER DETAILS*

Order ID: ${order.id}
Status: ${order.status.toUpperCase()}

Item: ${order.item}
Qty: ${order.qty}
Price: Rp ${order.price.toLocaleString('id-ID')}
Total: *Rp ${order.total.toLocaleString('id-ID')}*

Nama: ${order.name}
Alamat: ${order.address}

Created: ${order.createdAt.toLocaleString('id-ID')}
`.trim();
}

/**
 * Main bot logic
 */
async function startOrderBot() {
    console.log('🌀 Starting Order Management Bot...\n');

    const wa = new WhatsAppClient({
        sessionDir: './wa_sessions',
        
        // Message handler
        messageCallback: async (msg) => {
            const text = msg.text.toLowerCase().trim();
            const from = msg.from;
            
            console.log(`\n📨 [${msg.isGroup ? 'GROUP' : 'DM'}] ${msg.sender}: ${msg.text}`);
            
            // Ignore group messages (only DM for orders)
            if (msg.isGroup) {
                return;
            }
            
            // Command: pesan
            if (text.startsWith('pesan')) {
                const orderData = parseOrder(text);
                
                if (!orderData) {
                    await wa.reply(msg, 
                        '❌ Format salah!\n\n' +
                        'Format: pesan [item] [qty] [nama] [alamat]\n' +
                        'Contoh: pesan nasi goreng 2 Tama Jakarta'
                    );
                    return;
                }
                
                // Create order
                const orderId = generateOrderId();
                const order = saveOrder(orderId, orderData, from);
                
                // Send order confirmation
                await wa.reply(msg, formatOrderDetails(order));
                
                // Send QRIS for payment
                const qrisPath = path.join(__dirname, 'assets', 'qris.png');
                if (fs.existsSync(qrisPath)) {
                    await wa.sendImage(from, qrisPath, 
                        `💳 *PEMBAYARAN*\n\n` +
                        `Scan QRIS untuk bayar\n` +
                        `Total: Rp ${order.total.toLocaleString('id-ID')}\n\n` +
                        `Kirim bukti transfer setelah bayar`
                    );
                    
                    updateOrderStatus(orderId, OrderStatus.AWAITING_PAYMENT);
                } else {
                    await wa.sendMessage(from, 
                        '⚠️ QRIS tidak tersedia. Hubungi admin untuk pembayaran.'
                    );
                }
            }
            
            // Command: status
            else if (text === 'status' || text === 'cek pesanan') {
                const customerOrders = getCustomerOrders(from);
                
                if (customerOrders.length === 0) {
                    await wa.reply(msg, '📭 Belum ada pesanan');
                    return;
                }
                
                let response = '📋 *PESANAN ANDA*\n\n';
                customerOrders.slice(0, 5).forEach((order, idx) => {
                    response += `${idx + 1}. ${order.id}\n`;
                    response += `   ${order.item} x${order.qty}\n`;
                    response += `   Status: ${order.status}\n`;
                    response += `   Total: Rp ${order.total.toLocaleString('id-ID')}\n\n`;
                });
                
                await wa.reply(msg, response);
            }
            
            // Command: help
            else if (text === 'help' || text === 'bantuan') {
                const helpText = `
🌀 *ORDER BOT COMMANDS*

*PESAN*
pesan [item] [qty] [nama] [alamat]
Contoh: pesan nasi goreng 2 Tama Jakarta

*STATUS*
status atau cek pesanan
Lihat daftar pesanan anda

*KONFIRMASI*
Kirim foto bukti transfer untuk konfirmasi pembayaran

*BANTUAN*
help atau bantuan
Tampilkan pesan ini
                `.trim();
                
                await wa.reply(msg, helpText);
            }
            
            // Handle payment confirmation (image message)
            else if (msg.type === 'image') {
                const recentOrder = getCustomerOrders(from)
                    .find(o => o.status === OrderStatus.AWAITING_PAYMENT);
                
                if (recentOrder) {
                    await wa.reply(msg, 
                        `✅ Bukti transfer diterima!\n\n` +
                        `Order ID: ${recentOrder.id}\n` +
                        `Pembayaran sedang diverifikasi (1-5 menit)\n\n` +
                        `Anda akan mendapat notifikasi setelah verifikasi selesai.`
                    );
                    
                    updateOrderStatus(recentOrder.id, OrderStatus.PAID);
                    
                    // Simulate verification delay
                    setTimeout(async () => {
                        updateOrderStatus(recentOrder.id, OrderStatus.PROCESSING);
                        await wa.sendMessage(from,
                            `🎉 *PEMBAYARAN VERIFIED*\n\n` +
                            `Order ID: ${recentOrder.id}\n` +
                            `Pesanan sedang diproses\n\n` +
                            `Estimasi: 30-45 menit`
                        );
                    }, 5000); // 5 seconds for demo
                } else {
                    await wa.reply(msg, 
                        '⚠️ Tidak ada pesanan yang menunggu pembayaran.\n' +
                        'Ketik "status" untuk cek pesanan anda.'
                    );
                }
            }
            
            // Unknown command
            else {
                await wa.reply(msg, 
                    '❓ Perintah tidak dikenali\n' +
                    'Ketik "help" untuk daftar perintah'
                );
            }
        },
        
        // Connected callback
        connectedCallback: () => {
            console.log('\n✅ Order Bot is ready!');
            console.log(`Self: ${wa.getSelfJid()}`);
            console.log('Waiting for orders...\n');
        },
        
        // Disconnected callback
        disconnectedCallback: (reason) => {
            console.log(`\n❌ Bot disconnected: ${reason}`);
        },
    });

    // Connect (choose auth method)
    const readline = require('readline');
    const rl = readline.createInterface({
        input: process.stdin,
        output: process.stdout,
    });

    rl.question('Use pairing code? (y/n): ', async (answer) => {
        const usePairing = answer.toLowerCase() === 'y';
        let phoneNumber = null;

        if (usePairing) {
            rl.question('Enter WhatsApp number (format: 628xxx): ', async (phone) => {
                phoneNumber = phone.trim();
                rl.close();
                
                try {
                    await wa.connect(true, phoneNumber);
                } catch (error) {
                    console.error('Connection failed:', error);
                    process.exit(1);
                }
            });
        } else {
            rl.close();
            try {
                await wa.connect(false);
            } catch (error) {
                console.error('Connection failed:', error);
                process.exit(1);
            }
        }
    });

    // Graceful shutdown
    process.on('SIGINT', async () => {
        console.log('\n\n👋 Shutting down bot...');
        await wa.disconnect();
        process.exit(0);
    });
}

// Run bot
startOrderBot().catch(console.error);
