// State
let isRunning = false;
let settings = null;

// Listen for messages from background script
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    if (message.action === 'START_AUTOMATION') {
        isRunning = true;
        settings = message.settings;
        startConnecting();
    }
    else if (message.action === 'STOP_AUTOMATION') {
        isRunning = false;
    }
});

async function startConnecting() {
    if (!isRunning) return;

    // Check if we're on the search/people page
    if (!window.location.href.includes('linkedin.com/search/results/people')) {
        return;
    }

    // Get all connect buttons
    const connectButtons = Array.from(document.querySelectorAll('button'))
        .filter(button => button.textContent.includes('Connect'));

    for (let button of connectButtons) {
        if (!isRunning) break;

        // Check daily limit
        const { connectionsToday, dailyLimit } = await chrome.storage.local.get([
            'connectionsToday',
            'dailyLimit'
        ]);

        if (connectionsToday >= dailyLimit) {
            isRunning = false;
            break;
        }

        // Click connect button
        button.click();

        // Wait for modal to appear
        await new Promise(resolve => setTimeout(resolve, 1000));

        // Find and click "Add note" button if it exists
        const addNoteButton = Array.from(document.querySelectorAll('button'))
            .find(button => button.textContent.includes('Add a note'));
        
        if (addNoteButton) {
            addNoteButton.click();
            await new Promise(resolve => setTimeout(resolve, 500));

            // Fill in the note
            const noteTextarea = document.querySelector('textarea[name="message"]');
            if (noteTextarea) {
                noteTextarea.value = settings.connectionMessage;
                noteTextarea.dispatchEvent(new Event('input', { bubbles: true }));
            }
        }

        // Click send button
        const sendButton = Array.from(document.querySelectorAll('button'))
            .find(button => button.textContent.includes('Send'));
        
        if (sendButton) {
            sendButton.click();
            
            // Update connection count
            const newCount = connectionsToday + 1;
            await chrome.storage.local.set({ connectionsToday: newCount });
            
            // Send update to popup
            chrome.runtime.sendMessage({
                type: 'UPDATE_CONNECTIONS',
                count: newCount
            });
        }

        // Wait between connections
        await new Promise(resolve => setTimeout(resolve, 3000));
    }
}

// Watch for page changes to handle new results
const observer = new MutationObserver(() => {
    if (isRunning) {
        startConnecting();
    }
});

observer.observe(document.body, {
    childList: true,
    subtree: true
});