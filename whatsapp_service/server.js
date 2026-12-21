const express = require('express');
const { Client, LocalAuth, MessageMedia } = require('whatsapp-web.js');
const qrcode = require('qrcode-terminal');
const fs = require('fs');
const path = require('path');

const app = express();
const port = process.env.PORT || 3000;

app.use(express.json());

// Initialize WhatsApp Client with persistent session
const client = new Client({
    authStrategy: new LocalAuth(),
    puppeteer: { 
        headless: true,
        args: ['--no-sandbox', '--disable-setuid-sandbox', '--disable-dev-shm-usage']
    }
});

let isClientReady = false;

client.on('qr', (qr) => {
    // Generate and scan this code with your phone
    console.log('\n======================================================');
    console.log('📱 SCAN THIS QR CODE WITH YOUR WHATSAPP TO LINK ACCOUNT');
    console.log('======================================================\n');
    qrcode.generate(qr, { small: true });
});

client.on('ready', () => {
    console.log('\n✅ WhatsApp Client is READY! Connected to Smart Parking account.');
    isClientReady = true;
});

client.on('auth_failure', msg => {
    console.error('❌ Authentication failure', msg);
});

client.on('disconnected', (reason) => {
    console.log('❌ Client was logged out', reason);
    isClientReady = false;
});

client.initialize();

// Utility to format phone number to WhatsApp format
function formatPhone(phoneStr) {
    let cleaned = phoneStr.replace(/\D/g, '');
    // If it starts with 01, assume Egyptian number and add 2
    if (cleaned.startsWith('01') && cleaned.length === 11) {
        cleaned = '2' + cleaned;
    }
    // Append the @c.us suffix
    return cleaned + '@c.us';
}

// API Endpoint to send messages
app.post('/api/send', async (req, res) => {
    if (!isClientReady) {
        return res.status(503).json({ success: false, error: 'WhatsApp client not ready yet' });
    }

    try {
        const { phone, message, pdfPath } = req.body;

        if (!phone) {
            return res.status(400).json({ success: false, error: 'Phone number is required' });
        }

        const chatId = formatPhone(phone);
        
        let responseSent = false;

        if (pdfPath) {
            // Check if file exists
            if (!fs.existsSync(pdfPath)) {
                return res.status(400).json({ success: false, error: `PDF file not found at ${pdfPath}` });
            }

            try {
                const media = MessageMedia.fromFilePath(pdfPath);
                // Send media. We can include the message as the caption.
                await client.sendMessage(chatId, media, { caption: message });
                responseSent = true;
            } catch (err) {
                console.error('Error sending media:', err);
                return res.status(500).json({ success: false, error: err.toString() });
            }
        } else if (message) {
            // Send text only
            await client.sendMessage(chatId, message);
            responseSent = true;
        }

        if (responseSent) {
            console.log(`✉️  Message sent to ${phone}`);
            return res.json({ success: true, message: 'Message sent successfully' });
        } else {
            return res.status(400).json({ success: false, error: 'No message or pdfPath provided' });
        }

    } catch (error) {
        console.error('API Error:', error);
        res.status(500).json({ success: false, error: error.toString() });
    }
});

app.listen(port, () => {
    console.log(`🚀 Node.js WhatsApp API Server running on http://localhost:${port}`);
});
