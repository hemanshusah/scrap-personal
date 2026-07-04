// State
let isAutomationRunning = false;
let currentSettings = null;

// Initialize
chrome.runtime.onInstalled.addListener(() => {
    // Set initial state
    chrome.storage.local.set({
        connectionsToday: 0,
        credits: 100,
        lastReset: new Date().toISOString()
    });
});

// Listen for messages from popup
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    if (message.action === 'START_AUTOMATION') {
        isAutomationRunning = true;
        currentSettings = message.settings;
        startAutomation();
    }
    else if (message.action === 'STOP_AUTOMATION') {
        isAutomationRunning = false;
        stopAutomation();
    }
});

// Reset daily connections at midnight
setInterval(() => {
    const now = new Date();
    chrome.storage.local.get(['lastReset'], (data) => {
        const lastReset = new Date(data.lastReset);
        if (lastReset.getDate() !== now.getDate()) {
            chrome.storage.local.set({
                connectionsToday: 0,
                lastReset: now.toISOString()
            });
        }
    });
}, 1000 * 60 * 60); // Check every hour

function startAutomation() {
    // Send message to content script to start automation
    chrome.tabs.query({active: true, currentWindow: true}, (tabs) => {
        if (tabs[0] && tabs[0].url.includes('linkedin.com')) {
            chrome.tabs.sendMessage(tabs[0].id, {
                action: 'START_AUTOMATION',
                settings: currentSettings
            });
        }
    });
}

function stopAutomation() {
    // Send message to content script to stop automation
    chrome.tabs.query({active: true, currentWindow: true}, (tabs) => {
        if (tabs[0]) {
            chrome.tabs.sendMessage(tabs[0].id, {
                action: 'STOP_AUTOMATION'
            });
        }
    });
}