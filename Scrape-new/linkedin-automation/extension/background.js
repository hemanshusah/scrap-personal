let state = {
    isRunning: false,
    currentTab: null
};

// Handle extension installation
chrome.runtime.onInstalled.addListener(async () => {
    console.log('Extension installed');
    await chrome.storage.local.set({ isRunning: false });
});

// Listen for messages
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    console.log('Background received message:', message);

    if (message.type === 'START_AUTOMATION') {
        handleStartAutomation(message.settings, sender.tab?.id)
            .then(sendResponse)
            .catch(error => sendResponse({ success: false, error: error.message }));
        return true;
    }

    if (message.type === 'STOP_AUTOMATION') {
        handleStopAutomation()
            .then(sendResponse)
            .catch(error => sendResponse({ success: false, error: error.message }));
        return true;
    }
});

async function handleStartAutomation(settings, tabId) {
    try {
        // First, check if we have a LinkedIn tab
        const tabs = await chrome.tabs.query({ url: "*://www.linkedin.com/*" });
        let linkedInTab;

        if (tabs.length > 0) {
            linkedInTab = tabs[0];
        } else {
            // Create new LinkedIn tab if none exists
            linkedInTab = await chrome.tabs.create({
                url: 'https://www.linkedin.com',
                active: true
            });
            // Wait for tab to load
            await new Promise(resolve => setTimeout(resolve, 2000));
        }

        // Inject content script
        await chrome.scripting.executeScript({
            target: { tabId: linkedInTab.id },
            files: ['scripts/content.js']
        });

        // Wait a bit for the script to initialize
        await new Promise(resolve => setTimeout(resolve, 1000));

        // Update state
        state.isRunning = true;
        state.currentTab = linkedInTab.id;
        await chrome.storage.local.set({ isRunning: true, settings });

        // Send start message to content script
        await chrome.tabs.sendMessage(linkedInTab.id, {
            type: 'START_AUTOMATION',
            settings: settings
        });

        return { success: true };
    } catch (error) {
        console.error('Start automation error:', error);
        return { success: false, error: error.message };
    }
}

async function handleStopAutomation() {
    try {
        if (state.currentTab) {
            try {
                await chrome.tabs.sendMessage(state.currentTab, { type: 'STOP_AUTOMATION' });
            } catch (error) {
                console.log('Tab might be closed:', error);
            }
        }

        state.isRunning = false;
        state.currentTab = null;
        await chrome.storage.local.set({ isRunning: false });

        return { success: true };
    } catch (error) {
        console.error('Stop automation error:', error);
        return { success: false, error: error.message };
    }
}