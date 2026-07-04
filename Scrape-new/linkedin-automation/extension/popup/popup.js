// Wait for DOM to be fully loaded
document.addEventListener('DOMContentLoaded', function() {
    // DOM Elements
    const elements = {
        startBtn: document.getElementById('startBtn'),
        stopBtn: document.getElementById('stopBtn'),
        statusElement: document.getElementById('status'),
        connectionsCount: document.getElementById('connectionsCount'),
        searchQuery: document.getElementById('searchQuery'),
        location: document.getElementById('location'),
        messageTemplate: document.getElementById('messageTemplate'),
        activityLogs: document.getElementById('activityLogs')
    };

    let isRunning = false;

    // Initialize extension state
    init();

    async function init() {
        try {
            // Load saved settings
            const { settings, isRunning: savedIsRunning } = await chrome.storage.local.get(['settings', 'isRunning']);
            
            if (settings) {
                elements.searchQuery.value = settings.searchQuery || '';
                elements.location.value = settings.location || '';
                elements.messageTemplate.value = settings.messageTemplate || '';
            }

            isRunning = savedIsRunning || false;
            updateUI(isRunning);

            // Check if we're on LinkedIn
            const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
            if (!tabs[0].url.includes('linkedin.com')) {
                addLog('Please open LinkedIn to use this extension');
                elements.startBtn.disabled = true;
            }

            addLog('Extension initialized');
        } catch (error) {
            console.error('Initialization error:', error);
            addLog('Error initializing extension');
        }
    }

    // Function to add log entry
    function addLog(message) {
        if (!elements.activityLogs) return;

        const logEntry = document.createElement('div');
        logEntry.className = 'log-entry';
        
        const timestamp = new Date().toLocaleTimeString();
        logEntry.textContent = `${timestamp}: ${message}`;
        
        elements.activityLogs.insertBefore(logEntry, elements.activityLogs.firstChild);
        
        // Keep only last 50 logs
        while (elements.activityLogs.children.length > 50) {
            elements.activityLogs.removeChild(elements.activityLogs.lastChild);
        }

        console.log(`[${timestamp}] ${message}`);
    }

    // Update UI based on automation state
    function updateUI(running) {
        elements.startBtn.style.display = running ? 'none' : 'block';
        elements.stopBtn.style.display = running ? 'block' : 'none';
        elements.startBtn.disabled = false;
        elements.stopBtn.disabled = false;
        elements.statusElement.textContent = running ? 'Running' : 'Not Running';
        elements.statusElement.className = running ? 'value success' : 'value';
    }

    // Start automation
    async function startAutomation() {
        try {
            // Validate inputs
            if (!elements.searchQuery.value.trim()) {
                addLog('Please enter search keywords');
                return;
            }
            if (!elements.messageTemplate.value.trim()) {
                addLog('Please enter a connection message');
                return;
            }
    
            elements.startBtn.disabled = true;
            addLog('Starting automation...');
    
            const settings = {
                searchQuery: elements.searchQuery.value.trim(),
                location: elements.location.value.trim(),
                messageTemplate: elements.messageTemplate.value.trim()
            };
    
            // Send message to background script
            const response = await chrome.runtime.sendMessage({
                type: 'START_AUTOMATION',
                settings: settings
            });
    
            if (response.success) {
                isRunning = true;
                updateUI(true);
                addLog('Automation started successfully');
            } else {
                throw new Error(response.error || 'Failed to start automation');
            }
    
        } catch (error) {
            console.error('Error starting automation:', error);
            addLog(`Error: ${error.message}`);
            elements.startBtn.disabled = false;
        }
    }

    // Stop automation
    async function stopAutomation() {
        try {
            elements.stopBtn.disabled = true;
            addLog('Stopping automation...');

            const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
            if (tabs[0]) {
                chrome.tabs.sendMessage(tabs[0].id, {
                    type: 'STOP_AUTOMATION'
                }, response => {
                    if (chrome.runtime.lastError) {
                        addLog(`Error: ${chrome.runtime.lastError.message}`);
                        elements.stopBtn.disabled = false;
                        return;
                    }

                    isRunning = false;
                    chrome.storage.local.set({ isRunning: false });
                    updateUI(false);
                    addLog('Automation stopped successfully');
                });
            } else {
                addLog('No active LinkedIn tab found');
                elements.stopBtn.disabled = false;
            }

        } catch (error) {
            console.error('Error stopping automation:', error);
            addLog(`Error: ${error.message}`);
            elements.stopBtn.disabled = false;
        }
    }

    // Message listener
    chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
        console.log('Popup received message:', message);
        
        switch (message.type) {
            case 'LOG':
                addLog(message.message);
                break;
                
            case 'UPDATE_STATS':
                if (message.data.connectionsSent !== undefined) {
                    elements.connectionsCount.textContent = `${message.data.connectionsSent}/30`;
                }
                break;
                
            case 'STATUS_UPDATE':
                updateUI(message.data.isRunning);
                break;
        }
        
        sendResponse({ received: true });
        return true;
    });

    // Auto-save settings when they change
    [elements.searchQuery, elements.location, elements.messageTemplate].forEach(input => {
        input.addEventListener('input', async () => {
            try {
                const settings = {
                    searchQuery: elements.searchQuery.value,
                    location: elements.location.value,
                    messageTemplate: elements.messageTemplate.value
                };
                await chrome.storage.local.set({ settings });
            } catch (error) {
                console.error('Error saving settings:', error);
                addLog('Error saving settings');
            }
        });
    });

    // Button event listeners
    elements.startBtn.addEventListener('click', startAutomation);
    elements.stopBtn.addEventListener('click', stopAutomation);

    // Initial log
    addLog('Extension popup opened');
});