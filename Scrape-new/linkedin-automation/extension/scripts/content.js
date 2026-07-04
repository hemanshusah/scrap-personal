// Inject the script into the page
function injectScript() {
    console.log('LinkedIn Automator: Initializing...');
    
    const automator = new LinkedInAutomator();
    
    // Listen for messages from background script
    chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
        console.log('Content script received message:', message);
        
        try {
            if (message.type === 'START_AUTOMATION') {
                automator.initialize(message.settings);
                sendResponse({ success: true });
            } else if (message.type === 'STOP_AUTOMATION') {
                automator.stop();
                sendResponse({ success: true });
            }
        } catch (error) {
            console.error('Error handling message:', error);
            sendResponse({ success: false, error: error.message });
        }
        
        return true;
    });

    // Send ready message
    chrome.runtime.sendMessage({ 
        type: 'CONTENT_SCRIPT_LOADED',
        data: { url: window.location.href }
    });
}

// Only inject if not already present
if (!window.linkedInAutomatorInjected) {
    window.linkedInAutomatorInjected = true;
    injectScript();
}

// Your existing LinkedInAutomator class code here
// [Keep your existing LinkedInAutomator class implementation]
// Content Script for LinkedIn Automation
const initializeAutomation = () => {
    class LinkedInAutomator {
        constructor() {
            this.isRunning = false;
            this.settings = null;
            this.processedProfiles = new Set();
            this.currentPage = 1;
            this.port = null;
            this.setupConnection();
        }

        setupConnection() {
            try {
                // Create a long-lived connection
                this.port = chrome.runtime.connect({ name: "linkedin-automator" });
                
                if (this.port) {
                    this.port.onDisconnect.addListener(() => {
                        console.log('Port disconnected, cleaning up');
                        if (this.isRunning) {
                            this.stop();
                        }
                    });

                    this.port.onMessage.addListener((msg) => {
                        if (msg.type === 'PING') {
                            this.port.postMessage({ type: 'PONG' });
                        }
                    });
                }
            } catch (error) {
                console.error('Connection setup error:', error);
            }
        }

        async initialize(settings) {
            try {
                console.log('Initializing with settings:', settings);
                this.settings = settings;
                this.isRunning = true;
                this.log('Automation started');
                
                // Start the automation process
                await this.startAutomation();
            } catch (error) {
                this.log(`Initialization error: ${error.message}`);
            }
        }

        log(message) {
            const timestamp = new Date().toLocaleTimeString();
            console.log(`[${timestamp}] ${message}`);
            try {
                if (this.port && this.port.connected) {
                    this.port.postMessage({
                        type: 'LOG',
                        message: `${timestamp}: ${message}`
                    });
                } else {
                    chrome.runtime.sendMessage({
                        type: 'LOG',
                        message: `${timestamp}: ${message}`
                    });
                }
            } catch (error) {
                console.error('Error sending log:', error);
            }
        }

        async startAutomation() {
            while (this.isRunning) {
                try {
                    await this.processCurrentPage();
                    await this.wait(5000);
                } catch (error) {
                    this.log(`Error in automation loop: ${error.message}`);
                    await this.wait(5000);
                }
            }
        }

        async processCurrentPage() {
            try {
                // Check if we're on LinkedIn search page
                if (!window.location.href.includes('linkedin.com/search/results/people')) {
                    this.constructAndNavigateToSearch();
                    return;
                }

                // Find and process connections
                const profiles = await this.findConnectButtons();
                this.log(`Found ${profiles.length} potential connections`);

                for (const profile of profiles) {
                    if (!this.isRunning) break;
                    await this.sendConnectionRequest(profile);
                    await this.wait(this.getRandomDelay(20000, 40000));
                }

                // Move to next page if needed
                if (profiles.length === 0) {
                    await this.goToNextPage();
                }
            } catch (error) {
                this.log(`Error processing page: ${error.message}`);
            }
        }

        constructAndNavigateToSearch() {
            const baseUrl = 'https://www.linkedin.com/search/results/people/?';
            const params = new URLSearchParams({
                keywords: this.settings.searchQuery || '',
                page: this.currentPage.toString(),
                origin: 'GLOBAL_SEARCH_HEADER'
            });

            if (this.settings.location) {
                params.append('geoUrn', encodeURIComponent(this.settings.location));
            }

            const searchUrl = baseUrl + params.toString();
            this.log(`Navigating to: ${searchUrl}`);
            window.location.href = searchUrl;
        }

        async findConnectButtons() {
            const profiles = [];
            const results = document.querySelectorAll('.entity-result__item');
            
            for (const result of results) {
                if (this.processedProfiles.has(result)) continue;

                const connectButton = result.querySelector('button');
                if (connectButton?.textContent.toLowerCase().includes('connect') && 
                    !connectButton.textContent.toLowerCase().includes('pending')) {
                    
                    profiles.push({
                        container: result,
                        button: connectButton,
                        name: result.querySelector('.entity-result__title-text')?.textContent.trim() || '',
                        position: result.querySelector('.entity-result__primary-subtitle')?.textContent.trim() || ''
                    });
                }
            }
            return profiles;
        }

        async sendConnectionRequest(profile) {
            try {
                this.log(`Attempting to connect with ${profile.name}`);
                
                profile.button.click();
                await this.wait(2000);

                // Look for Add Note button
                const addNoteButton = Array.from(document.querySelectorAll('button'))
                    .find(btn => btn.textContent.toLowerCase().includes('add a note'));
                
                if (addNoteButton) {
                    addNoteButton.click();
                    await this.wait(2000);

                    const messageTextarea = document.querySelector('textarea[name="message"]');
                    if (messageTextarea && this.settings.messageTemplate) {
                        const message = this.settings.messageTemplate
                            .replace('{firstName}', profile.name.split(' ')[0])
                            .replace('{position}', profile.position);
                        
                        messageTextarea.value = message;
                        messageTextarea.dispatchEvent(new Event('input', { bubbles: true }));
                        await this.wait(1000);
                    }
                }

                // Find and click send button
                const sendButton = Array.from(document.querySelectorAll('button'))
                    .find(btn => 
                        btn.textContent.toLowerCase().includes('send') || 
                        btn.textContent.toLowerCase().includes('connect')
                    );

                if (sendButton) {
                    sendButton.click();
                    this.processedProfiles.add(profile.container);
                    this.log(`Successfully connected with ${profile.name}`);
                    
                    try {
                        chrome.runtime.sendMessage({
                            type: 'CONNECTION_SENT',
                            data: {
                                name: profile.name,
                                time: new Date().toISOString()
                            }
                        });
                    } catch (error) {
                        console.error('Error sending connection update:', error);
                    }
                    
                    return true;
                }

                return false;
            } catch (error) {
                this.log(`Error sending connection: ${error.message}`);
                return false;
            }
        }

        async goToNextPage() {
            this.currentPage++;
            this.log(`Moving to page ${this.currentPage}`);
            this.constructAndNavigateToSearch();
            await this.wait(5000);
        }

        getRandomDelay(min, max) {
            return Math.floor(Math.random() * (max - min + 1)) + min;
        }

        wait(ms) {
            return new Promise(resolve => setTimeout(resolve, ms));
        }

        stop() {
            this.isRunning = false;
            this.log('Automation stopped');
        }
    }

    // Create automator instance
    const automator = new LinkedInAutomator();

    // Listen for messages with safe error handling
    chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
        try {
            console.log('Content script received message:', message);

            switch (message.type) {
                case 'START_AUTOMATION':
                    automator.initialize(message.settings);
                    sendResponse({ success: true });
                    break;
                case 'STOP_AUTOMATION':
                    automator.stop();
                    sendResponse({ success: true });
                    break;
                default:
                    sendResponse({ success: false, error: 'Unknown message type' });
            }
        } catch (error) {
            console.error('Error handling message:', error);
            sendResponse({ success: false, error: error.message });
        }
        return true;
    });

    // Handle page visibility
    document.addEventListener('visibilitychange', () => {
        if (automator.isRunning) {
            if (document.hidden) {
                console.log('Page hidden');
            } else {
                console.log('Page visible');
            }
        }
    });

    // Cleanup on page unload
    window.addEventListener('beforeunload', () => {
        if (automator.isRunning) {
            automator.stop();
        }
    });

    // Notify that content script is ready
    try {
        chrome.runtime.sendMessage({ 
            type: 'CONTENT_SCRIPT_LOADED',
            data: { url: window.location.href }
        });
        console.log('Content script loaded and ready');
    } catch (error) {
        console.error('Error sending ready message:', error);
    }
};

// Check for extension context and initialize
if (typeof chrome !== 'undefined' && chrome.runtime) {
    initializeAutomation();
} else {
    console.warn('Not in extension context - automation disabled');
}
